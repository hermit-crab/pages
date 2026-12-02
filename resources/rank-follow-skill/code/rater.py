import math
from collections import namedtuple

import openskill.models
from trueskill import TrueSkill

StandardRating = namedtuple('StandardRating', ['mu', 'sigma'])


def to_standard_rating(rating, rater):
    mu_std = (rating.mu - rater.mu) / rater.sigma
    sigma_std = rating.sigma / rater.sigma
    return StandardRating(mu_std, sigma_std)


def to_standard_rating_teams(ratings, rater):
    return [[to_standard_rating(r, rater) for r in team] for team in ratings]


def ratings_as_dict(input_teams, ratings):
    return {
        input_teams[team_i][p_i]: rating
        for team_i, ratings in enumerate(ratings)
        for p_i, rating in enumerate(ratings)
    }


def copy_rating(rating, rater, **kw):
    attrs = {k: getattr(rating, k) for k in rater.rating_attrs}
    attrs.update(kw)
    return rater.rating(**attrs)


def _copy_model_attrs(self, attrs):
    self.name = self.model.__class__.__name__
    for attr in attrs:
        if hasattr(self.model, attr):
            setattr(self, attr, getattr(self.model, attr))


class DumbRanking:
    '''Give fixed flat amount to winners, subtract same from losers. Predict everything as 50:50.'''

    rating_attrs = ['mu', 'sigma']

    def __init__(self, gain=0):
        self.mu = 0
        self.sigma = 1
        self.gain = gain

    def rate(self, teams, ranks):
        new_ratings = [[] for _ in teams]
        for ti, team in enumerate(teams):
            won = ranks[ti] == 0
            for r in team:
                gain = self.gain if won else -self.gain
                new_ratings[ti].append(StandardRating(mu=r.mu + gain, sigma=r.sigma))
        return new_ratings

    def rating(self, mu=0, sigma=1):
        return StandardRating(mu, sigma)

    def predict(self, teams):
        return [1/len(teams) for _ in teams]


class WengLinRanking:
    '''Thin wrapper around Weng&Lin algorithm implemented in OpenSkill package.'''

    rating_attrs = ['mu', 'sigma']

    def __init__(self, mu=0, sigma=1, beta=0.5, tau=0.01, model=openskill.models.BradleyTerryFull, **kw):
        self.model = model(mu=mu, sigma=sigma, beta=beta, tau=tau, **kw)
        _copy_model_attrs(self, ['mu', 'sigma', 'beta', 'tau', 'kappa', 'epsilon'])

    def rate(self, teams, ranks=None, scores=None, weights=None):
        return self.model.rate(teams, ranks=ranks, scores=scores, weights=weights)

    def rating(self, mu=None, sigma=None):
        return self.model.rating(mu, sigma)

    def predict(self, teams):
        # XXX: incorrect for Thurstone-Mosteller
        return predict_wenglin_bt(teams, self.beta)


class TrueSkillRanking:
    '''Thin wrapper around TrueSkill algorithm implemented in TrueSkill package.'''

    rating_attrs = ['mu', 'sigma']

    def __init__(self, mu=0, sigma=1, beta=0.5, tau=0.01, draw_probability=0.01, backend='scipy'):
        self.model = TrueSkill(mu=mu, sigma=sigma, beta=beta, tau=tau, draw_probability=draw_probability, backend=backend)
        _copy_model_attrs(self, ['mu', 'sigma', 'beta', 'tau', 'draw_probability'])

    def rate(self, teams, ranks, weights=None):
        return self.model.rate(teams, ranks=ranks, weights=weights)

    def rating(self, mu=None, sigma=None):
        return self.model.create_rating(mu, sigma)

    def predict(self, teams):
        return predict_trueskill(teams, self.beta)


class EloRanking:
    '''Standard Elo implementation for 1v1 matches.'''

    rating_attrs = ['mu', 'sigma', 'k']
    # sigma in the rating just for compatibility

    def __init__(self, mu=0, k=30/200, curve='logistic'):
        assert curve in ('logistic', 'normal')
        # logistic being the commonly used one and normal being the original formulation
        self.mu = mu
        self.k = k
        self.sigma = 1 # just to represent SD of the assumed curves
        self._predict = self._p_logistic if curve == 'logistic' else self._p_normal

    def rate(self, teams, ranks):
        (r0,), (r1,) = teams
        p0 = self._predict(r0.mu - r1.mu)
        a0, a1 = ranks[1], ranks[0]
        return [
            [EloRating(r0.mu + r0.k * (a0 - p0), r0.sigma, r0.k)],
            [EloRating(r1.mu + r1.k * (a1 - (1.0 - p0)), r1.sigma, r1.k)]
        ]

    def rating(self, mu=None, sigma=None, k=None):
        # sigma param ignored
        return EloRating(
            mu=mu if mu is not None else self.mu,
            sigma=self.sigma,
            k=k if k is not None else self.k
        )

    def predict(self, teams):
        prob0 = self._predict(teams[0][0].mu - teams[1][0].mu)
        return [prob0, 1-prob0]

    def _p_logistic(self, d):
        return 1.0 / (1.0 + 10.0 ** (-d / 2))

    def _p_normal(self, d):
        # optimized from: norm.cdf(d / (200 * math.sqrt(2)))
        # 200 taken out eventually, I'll just use stddev=1 to have same default scale as other rankers
        return 0.5 * math.erfc(-d / 2)


EloRating = namedtuple('EloRating', EloRanking.rating_attrs)


class EloTeamRanking(EloRanking):
    '''
    Elo adapted to teams.
    Assumes 2 teams of equal size, just takes their mean value, ranks as 1v1 then copies gain/loss to each member.
    '''

    def predict(self, teams):
        teams_1v1 = self._to_1v1(teams)
        return super().predict(teams_1v1)

    def rate(self, teams, ranks):
        # assert all((r.k, r.sigma) == (self.k, self.sigma) for team in teams for r in team)
        teams_1v1 = self._to_1v1(teams)
        teams_1v1_new = super().rate(teams_1v1, ranks)
        delta = teams_1v1_new[0][0].mu - teams_1v1[0][0].mu
        return [
            [self.rating(r.mu+delta) for r in teams[0]],
            [self.rating(r.mu-delta) for r in teams[1]]
        ]

    def _to_1v1(self, teams):
        return [
            [self.rating(sum(r.mu for r in teams[0])/len(teams[0]))],
            [self.rating(sum(r.mu for r in teams[1])/len(teams[1]))]
        ]


class WinrateBoostedRanking:
    '''
    Winrate boosting algorithm. Takes any base model (e.g. Elo or TrueSkill).
    Maintains a window of outcomes per player.
    Rates a match using base model then multiplies the gain/loss by winrate on top of that.
    '''

    rating_attrs = ['mu', 'sigma', 'window', 'played_matches', 'mul', 'orig']

    def __init__(self, model, window_size=16, recency_slope=.5, min_margin=.2, boost_min=1.1, boost_max=2.1):
        self.model = model
        self.window_size = window_size
        self.min_margin = min_margin
        self.boost_min = boost_min
        self.boost_max = boost_max
        self.recency_weights = [1+i*recency_slope for i in range(self.window_size)]
        self.weighted_total = sum(self.recency_weights)
        _copy_model_attrs(self, ['mu', 'sigma', 'beta'])

    def rate(self, teams, ranks, selective=None, **kw):
        ratings_after = self.model.rate([[r.orig for r in t] for t in teams], ranks, **kw)
        custom_ratings_after = [[] for _ in teams]
        selective = selective or [[True for r in t] for t in teams]

        for ti, (team_before, team_after) in enumerate(zip(teams, ratings_after)):
            won = ranks[ti] == 0
            for i, (r_before, r_after) in enumerate(zip(team_before, team_after)):
                window = r_before.window[:] + [won]
                ws = self.window_size
                mul = 1
                if len(window) > ws:
                    window = window[len(window)-ws:]
                if len(window) == ws:
                    weighted_wins = sum(wt*win for wt, win in zip(self.recency_weights, window))
                    margin = weighted_wins/self.weighted_total - .5
                    positive_rate = margin > 0
                    if abs(margin) >= self.min_margin and won == positive_rate and selective[ti][i]:
                        mul = self.mul_for(margin)

                deltamu = r_after.mu - r_before.mu
                boosted_mu = r_before.mu + deltamu*mul

                params = {k: getattr(r_after, k) for k in self.model.rating_attrs}
                params['mu'] = boosted_mu
                r_after = self.model.rating(**params)
                custom_ratings_after[ti].append(
                    WinrateBoostedRating(
                        mu=r_after.mu,
                        sigma=r_after.sigma,
                        played_matches=r_before.played_matches + 1,
                        mul=mul,
                        window=window,
                        orig=r_after,
                    )
                )
        return custom_ratings_after

    def rating(self, **kw):
        orig = self.model.rating(**kw)
        return WinrateBoostedRating(mu=orig.mu, sigma=orig.sigma, played_matches=0, window=[], mul=1, orig=orig)

    def predict(self, teams):
        return self.model.predict(teams)

    def mul_for(self, margin):
        return self.boost_min + (abs(margin) - self.min_margin) / (.5 - self.min_margin) * (self.boost_max - self.boost_min)

    def wr_info(self, window):
        # debug function
        if len(window) != self.window_size:
            return
        weighted_wins = sum(wt*win for wt, win in zip(self.recency_weights, window))
        margin = weighted_wins/self.weighted_total - .5
        mul = 1
        won_last = window[-1]
        positive_rate = margin > 0
        if abs(margin) >= self.min_margin and won_last == positive_rate:
            mul = self.mul_for(margin)
        return weighted_wins/self.weighted_total, mul


WinrateBoostedRating = namedtuple('WinrateBoostedRating', WinrateBoostedRanking.rating_attrs)


class PressurizedTrueSkill(TrueSkillRanking):

    def __init__(self, threshold=4, alt_tau=.01, **kw):
        super().__init__(**kw)
        self.threshold = threshold
        kw['tau'] = alt_tau
        self.model_tight = TrueSkill(**kw)

    def rate(self, teams, ranks, weights=None):
        new_ratings = self.model.rate(teams, ranks=ranks, weights=weights)
        new_ratings_alt = None
        for ti, t in enumerate(teams):
            for pi, r in enumerate(t):
                if abs(r.mu) > self.threshold:
                    if not new_ratings_alt:
                        new_ratings = [list(new_ratings[0]), list(new_ratings[1])]
                        new_ratings_alt = self.model_tight.rate(teams, ranks=ranks, weights=weights)
                    new_ratings[ti][pi] = new_ratings_alt[ti][pi]
        return new_ratings


def predict_trueskill(teams, beta):
    a, b = teams
    sigsq = (len(a) + len(b)) * beta**2 + sum(r.sigma**2 for r in a) + sum(r.sigma**2 for r in b)
    d = sum(r.mu for r in a) - sum(r.mu for r in b)
    p = 0.5 * math.erfc(-d / math.sqrt(2 * sigsq))
    return [p, 1 - p]


def predict_wenglin_bt(teams, beta):
    a, b = teams
    sum_sigma = sum(r.sigma**2 for r in a) + sum(r.sigma**2 for r in b)
    x = (sum(r.mu for r in a) - sum(r.mu for r in b)) / math.sqrt(2 * beta**2 + sum_sigma)
    p = 1 / (1 + math.exp(-x))
    return [p, 1 - p]
