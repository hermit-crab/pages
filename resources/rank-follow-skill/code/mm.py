import random
from dataclasses import dataclass
from typing import Any

import numpy as np


class Matchmaker:

    def __init__(self, population: dict):
        self.population = population
        self.carry_overs = []

    def create_teams(self, player_ids, method='snake'):
        half = len(player_ids) // 2
        if method == 'none':
            return [player_ids[:half], player_ids[half:]]
        elif method == 'snake':
            player_ids = sorted(player_ids, key=lambda p: self.population[p]['mmr'].mu)
            teams = [[], []]
            for i, p in enumerate(player_ids):
                teams[i % 4 in (1, 2)].append(p)
            random.shuffle(teams)
            return teams

    def rate_outcome(self, rater, teams, team_a_won, update=True):
        team_ranks = [0, 1] if team_a_won else [1, 0]
        new_ratings = rater.rate([[self.population[p]['mmr'] for p in t] for t in teams], team_ranks)
        if not update:
            return new_ratings
        for team, t_ratings in zip(teams, new_ratings):
            for pid, mmr in zip(team, t_ratings):
                    self.population[pid]['mmr'] = mmr
                    self.population[pid]['played'] += 1
        return new_ratings

    def matches_for_pool(self, player_ids, match_size, method='random', **kw):
        return {
            'buckets': self.buckets_draw,
            'random': self.random_draw,
            'greedy': self.greedy_draw,
            'hypergreedy': self.hypergreedy_draw,
        }[method](player_ids, match_size, **kw)

    def random_draw(self, player_ids, match_size):
        pool = list(player_ids)
        random.shuffle(pool)
        s = match_size
        for i in range(len(pool)//s):
            yield pool[i*s:i*s+s]
        self.carry_overs = pool[-(len(pool) % s):]

    def buckets_draw(self, player_ids, match_size,
            bucket_size=1/5,
            quality=False,
            lobby_maker=None,
            predictor=None,
            good_nplayed=60,
            samples=3,
        ):

        if lobby_maker is None:
            lobby_maker = self.create_teams

        if quality is None or quality is True:
            assert predictor
            good_n = good_nplayed
            played_maxval = (good_n**2)*match_size
            def quality(teams):
                ratings = [[self.population[pid]['mmr'] for pid in t] for t in teams]
                margin = abs(.5 - predictor(ratings)[0])
                played = sum(min(good_n, self.population[pid]['played'])**2 for t in teams for pid in t)
                return (1-margin/.5) * (played/played_maxval)

        key = lambda pid: self.population[pid]['mmr'].mu // bucket_size
        bucketeer = Bucketeer(player_ids, key=key)
        consumed = set()
        while len(player_ids) - len(consumed) >= match_size:
            seed_pid = next(sample_from_buckets(bucketeer.buckets.values(), 1))
            while self.carry_overs:
                pid = self.carry_overs.pop()
                if pid not in consumed:
                    seed_pid = pid
                    break
            bucketeer.remove(seed_pid)
            consumed.add(seed_pid)
            bucket_keys = [key(seed_pid)]
            while True:
                bucket_keys = [bucket_keys[0]-1, *bucket_keys, bucket_keys[-1]+1]
                buckets = [bucketeer.buckets[k] for k in bucket_keys if k in bucketeer.buckets]
                if sum(len(b) for b in buckets) >= match_size-1:
                    break

            if quality is False:
                selected_ids = list(sample_from_buckets(buckets, match_size-1))
                for pid in selected_ids:
                    bucketeer.remove(pid)
                    consumed.add(pid)
                yield [seed_pid, *selected_ids]
            else:
                candidate_groups = [lobby_maker([seed_pid, *sample_from_buckets(buckets, match_size-1)]) for _ in range(samples)]
                teams = sorted(candidate_groups, key=quality)[-1]
                for t in teams:
                    for pid in t:
                        if pid != seed_pid:
                            bucketeer.remove(pid)
                            consumed.add(pid)
                yield teams

        self.carry_overs = [pid for b in bucketeer.buckets.values() for pid in b]

    def greedy_draw(self, player_ids, match_size):
        '''greedy algo, sorts pool by mmr, picks random seed and plucks contigious chunk around them'''
        pool = sorted(player_ids, key=lambda pid: self.population[pid]['mmr'].mu)
        while len(pool) >= match_size:
            seed_i = np.random.randint(len(pool))
            while self.carry_overs:
                try:
                    seed_i = pool.index(self.carry_overs.pop())
                    break
                except ValueError:
                    # carry_over pid already consumed by mm in this period
                    pass
            mu = lambda i: self.population[pool[i]]['mmr'].mu
            shift_l = shift_r = 1
            while shift_l+shift_r < match_size+1:
                if seed_i-shift_l < 0: shift_r += 1
                elif seed_i+shift_r >= len(pool): shift_l += 1
                elif mu(seed_i) - mu(seed_i-shift_l) > mu(seed_i+shift_r) - mu(seed_i):
                    shift_r += 1
                else:
                    shift_l += 1

            selected_ids = pool[seed_i-shift_l+1:seed_i+shift_r]
            yield selected_ids
            del pool[seed_i-shift_l+1:seed_i+shift_r]
        self.carry_overs = pool

    def hypergreedy_draw(self, player_ids, match_size):
        '''greedy algo, sorts pool by mmr, outputs chunks from start to end of pool sequentially'''
        pool = sorted(player_ids, key=lambda pid: self.population[pid]['mmr'].mu)
        to_carry_over = np.random.choice(len(pool), size=len(pool) % match_size, replace=False)
        # XXX lack of selection priority for carry overs
        self.carry_overs = [pool.pop(i) for i in sorted(to_carry_over, reverse=True)]
        for i in range(0, len(pool), match_size):
            yield pool[i:i+match_size]


class Bucketeer:

    def __init__(self, elems, key, id=lambda e: e):
        self.key_fn = key
        self.buckets = {}
        self.identities = {}
        self.id = id
        for elem in (elems or []):
            self.add(elem)

    def add(self, elem):
        key = self.key_fn(elem)
        self.buckets.setdefault(key, [])
        self.buckets[key].append(elem)
        self.identities[self.id(elem)] = _BucketElementInfo(
            last_bucket_key=key,
            idx_in_bucket=len(self.buckets[key]) - 1
        )

    def remove(self, elem):
        id_ = self.id(elem)
        elem_info = self.identities[id_]
        bucket = self.buckets[elem_info.last_bucket_key]
        idx = elem_info.idx_in_bucket
        bucket[idx], bucket[-1] = bucket[-1], bucket[idx]
        self.identities[self.id(bucket[idx])].idx_in_bucket = idx
        popped = bucket.pop()
        assert popped is elem # XXX
        del self.identities[id_]

    def update(self, elem):
        self.remove(elem)
        self.add(elem)

    def __repr__(self):
        return '[' + ', '.join(f'{k}:[{len(self.buckets[k])}]' for k in sorted(self.buckets)) + ']'


@dataclass
class _BucketElementInfo:
    last_bucket_key: Any
    idx_in_bucket: int


def sample_from_buckets(buckets, k):
    '''random sample from a list of lists without merging them (as if it was one big list)'''
    for i in random.sample(range(sum(len(b) for b in buckets)), k):
        for b in buckets:
            if i > len(b)-1:
                i -= len(b)
            else:
                yield b[i]
                break
        else:
            raise Exception
