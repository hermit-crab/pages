from collections import defaultdict

import numpy as np
from mm import Matchmaker
from rater import ratings_as_dict
from svgpathtools import parse_path


def run_rankings(rater, matches, predictors=None):
    if predictors is None:
        predictors = {'P': rater.predict}
    player_ratings = defaultdict(rater.rating)
    for match in matches:
        prior_ratings = [[player_ratings.get(p, rater.rating()) for p in team] for team in match['teams']]
        new_ratings = rater.rate(prior_ratings, ranks=match['ranks'])
        player_ratings.update(ratings_as_dict(match['teams'], new_ratings))
        yield dict(
            teams=match['teams'],
            ranks=match['ranks'],
            prior_ratings=prior_ratings,
            new_ratings=new_ratings,
            win_probs={k: fn(prior_ratings) for k, fn in predictors.items()}
        )


def simulate_match(teams, rater, mm: Matchmaker, predictor=None, update=True):
    if predictor is None:
        predictor = rater.predict
    true_ratings = [[mm.population[pid]['true'] for pid in t] for t in teams]
    sim_probs = predictor(true_ratings)
    team_a_won = np.random.rand() < sim_probs[0]
    prior_ratings = [[mm.population[pid]['mmr'] for pid in t] for t in teams]
    new_ratings = mm.rate_outcome(rater, teams, team_a_won, update=update)
    return dict(
        teams=teams,
        ranks=[0, 1] if team_a_won else [1, 0],
        prior_ratings=prior_ratings,
        new_ratings=new_ratings,
        true_ratings=true_ratings,
        win_probs={'P': predictor(prior_ratings), 'S': sim_probs},
    )


def activity_season_sim(mm: Matchmaker):
    max_activity = max([p['activity'] for p in mm.population.values()])
    period_count = max_activity + 10 # pad for carry overs
    # NOTE: due to carry overs and edge cases, player may end up with fewer
    # matches than specified, that's permissible

    period_pools = [set() for _ in range(period_count)]
    for pid, player in mm.population.items():
        for period in np.random.choice(max_activity, size=player['activity'], replace=False):
            period_pools[int(period)].add(pid)

    mm.carry_overs = [] # XXX: hidden temporal coupling
    for period in range(period_count):
        yield period_pools[period]
        for pid in mm.carry_overs:
            for next_period in range(period + 1, period_count):
                if pid not in period_pools[next_period]:
                    period_pools[next_period].add(pid)
                    break


class PlayerActivityModel:

    def __init__(self, active=None, loyal=None, global_churn=0):
        self.T = ab, ba = .50, .14 # P(inactive->active) P(active->inactive)
        active_tot_prob = ab/(ab+ba)
        tot_loyals = .05
        self.loyal = np.random.random() < tot_loyals if loyal is None else loyal
        self.churn_chance = global_churn * (1 - tot_loyals) if not self.loyal else 0
        self._any_activity = False
        self.active = np.random.random() < active_tot_prob if active is None else active
        self.drawn_mean = mean = max(np.random.negative_binomial(2.0, 0.02436), 20)
        var = (mean*0.7227+11.1757)**2
        # negbin params
        self.p = mean / var
        self.n = mean**2 / (var - mean)

    def __call__(self):
        if self._any_activity and np.random.random() < self.churn_chance:
            return None
        ab, ba = self.T
        activity = np.random.negative_binomial(self.n, self.p) if self.active else 0
        self.active = np.random.random() < (ab if not self.active else 1 - ba)
        self._any_activity = True
        return activity


def spline_interp(name, a, b, periods, steppy=1):
    path = parse_path({
        'linear': 'M 0,0 1,-1',
        'madeup': 'm 18.497368,186.01579 c 20.190789,-3.51711 17.500733,-15.31184 30.481578,-20.84211 10.942616,-4.66191 16.28188,7.61573 26.703947,-1.95394 6.517586,-5.98453 14.961225,-13.16704 25.469777,-19.30584 20.39396,-11.91357 37.31707,-11.82706 37.31707,-11.82706',
    }.get(name) or name)
    points = np.array([(p.real, -p.imag) for p in [path.point(t) for t in np.linspace(0, 1, 1000)]])
    points -= points[0]
    points /= points[-1]
    x, y = points.T
    yy = np.interp(np.linspace(0, 1, periods), x, y)
    yy = yy*(b-a)+a
    yy_stepped = [yy[i-i%steppy] for i in range(len(yy))]
    yy_stepped[-1] = yy[-1]
    return yy_stepped
