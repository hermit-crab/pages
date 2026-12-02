import numpy as np
from experiments import (PlayerActivityModel, activity_season_sim,
                         simulate_match, spline_interp)
from mm import Matchmaker
from rater import TrueSkillRanking, WinrateBoostedRanking
from scipy import stats

# CODE JUST FOR REFERENCE
# if you want to run it, good luck

# PHASE 1 ######################################################################

def make_player(rater, loyal=False):
    return {
        'mmr': rater.rating(),
        'true': rater.rating(mu=stats.norm.rvs(scale=1), sigma=1e-5),
        'activity_model': PlayerActivityModel(loyal=loyal, global_churn=.00),
        'played': 0,
    }

popsize, match_size = 30_000, 12
rater = TrueSkillRanking(beta=.5, tau=.0435, draw_probability=0.0268, backend='scipy')
mm = Matchmaker({pid: make_player(rater, loyal=None) for pid in range(popsize)})

for season_n in range(1, 4):

    # get current population spread
    active_mu = [p['mmr'].mu for p in mm.population.values() if p['played'] > 50]
    std = np.std(active_mu) if len(active_mu) else 1

    # define season player activity
    for pid in mm.population:
        p = mm.population[pid]
        p['activity'] = p['activity_model']()
        if p['activity'] is None:
            p = mm.population[pid] = make_player(rater) # XXX: ID reuse
            p['activity'] = p['activity_model']()

        # Force minimal activity:
        # if season_n == 2:
        #     p['activity'] += max(0, 40 - p['played'] - p['activity'])

        # Soft reset strategy:
        # if season_n == 3:
        #     r = p['mmr']
        #     sigma = r.sigma if r.sigma > .5 else min(.5, r.sigma+.2)
        #     p['mmr'] = rater.rating((r.mu/std)*.9, sigma)

    # run season matches
    for period_n, pool in enumerate(activity_season_sim(mm)):
        matchups = list(mm.matches_for_pool(pool, match_size, method='buckets', bucket_size=max(.8, std)/4))
        matchups = [mm.create_teams(pids) for pids in matchups]
        for teams in matchups:
            simulate_match(teams, rater, mm)

# PHASE 2 ######################################################################

rater = WinrateBoostedRanking(rater)
for p in mm.population.values():
    r = p['mmr']
    p['mmr'] = rater.rating(mu=r.mu, sigma=r.sigma)

top_active = sorted(mm.population.values(), key=lambda p: -p.get('played', 0))
top_active = top_active[:int(len(top_active)*.05)] # top 5%
csigma = np.quantile([p['mmr'].sigma for p in top_active], .2) # calibrated sigma
pop_true, pop_mu = np.asarray([(p['true'].mu, p['mmr'].mu) for p in top_active]).T
slope = np.polyfit(pop_true, pop_mu, 1)[0]
# yes, ignoring intercept, it also doesn't fully unbias but I leave it as an excercise to reader (lazy)

mua, mub, activity, seasons, curve = -1.6, 2.75, 300, 5, 'madeup'
true_path = spline_interp(curve, mua/slope, mub/slope, activity*seasons, 5)
mm.population[popsize+1] = {
    'mmr': rater.rating(mu=mua, sigma=csigma),
    'true': rater.rating(mu=true_path[0], sigma=1e-5),
    'true_path': true_path, 'activity': activity, 'played': 0,
}
subject_matches = []

for _ in range(seasons+1):
    for pid in mm.population:
        if pid >= popsize:
            continue
        p = mm.population[pid]
        p['activity'] = p['activity_model']()

    for pool in activity_season_sim(mm):
        # matchups = list(mm.matches_for_pool(pool, match_size, method='random'))
        # matchups = [mm.create_teams(pids, method='none') for pids in matchups]
        # matchups = list(mm.matches_for_pool(pool, match_size, method='buckets', bucket_size=slope/4,
        #                                    quality=None, predictor=rater.predict, samples=10))
        matchups = list(mm.matches_for_pool(pool, match_size, method='buckets', bucket_size=slope/4))
        matchups = [mm.create_teams(pids) for pids in matchups]
        for teams in matchups:
            if all(pid < popsize for t in teams for pid in t):
                continue
            match = simulate_match(teams, rater, mm, update=False)
            subject_matches.append(match)
            for t, t_rs in zip(match['teams'], match['new_ratings']):
                for pid, r in zip(t, t_rs):
                    p = mm.population[pid]
                    if pid >= popsize:
                        p['mmr'] = r
                        p['played'] += 1
                        next_truth = p['true_path'][p['played'] if p['played'] < len(p['true_path']) else -1]
                        p['true'] = rater.rating(mu=next_truth, sigma=1e-5)
