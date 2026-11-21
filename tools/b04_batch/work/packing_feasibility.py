#!/usr/bin/env python3
"""Check feasibility of packing B04-2 chips into N columns under simulate.py constraints.
Constraint (derived): sum(column max HW) <= 1769.475 for N=8 (x-span limit),
more generally: 2*sum(CW) + 224.5 <= 3763.45  ->  sum(CW) <= 1769.475.
"""
from itertools import product
from collections import Counter
import functools

# type: (HW, L, VH, count, name)
T = {
    'A': (192.3, 1019.7, 486.0, 6, 'PDIP20'),
    'B': (176.4, 803.1, 381.5, 10, 'DIP16-L20.4'),
    'C': (181.5, 779.5, 381.5, 4, 'DIP16-L19.8'),
    'D': (181.5, 787.4, 331.5, 1, 'DIP14'),
    'E': (342.6, 1456.7, 685.5, 4, 'PDIP28'),
}
AV = 3204.4  # usable board height for center span + top/bottom pad extents


def fits(types):
    Ls = sorted([T[t][1] for t in types])
    Vs = sorted([T[t][2] for t in types])
    # center span = sum(L) - L_top - L_bot + (L_top+L_bot)/2 ; choose smallest L at ends
    cspan = sum(Ls) - Ls[0] - Ls[-1] + (Ls[0] + Ls[-1]) / 2
    return cspan + Vs[0] + Vs[-1] <= AV + 0.01


comps = {}
keys = list(T)
for n in range(1, 5):
    for combo in product(keys, repeat=n):
        if tuple(sorted(combo)) != tuple(combo):
            continue
        if not fits(combo):
            continue
        comps[tuple(sorted(combo))] = max(T[t][0] for t in combo)

print('feasible column compositions:', len(comps))
for k, v in sorted(comps.items(), key=lambda x: x[1]):
    print('  ', ''.join(k), 'CW=', v)

TARGET = (6, 10, 4, 1, 4)  # A,B,C,D,E counts
ORDER = ['A', 'B', 'C', 'D', 'E']


@functools.lru_cache(None)
def dp(state, ncol):
    """state = tuple of remaining counts; returns (min_cw_sum, composition_list) or None."""
    if sum(state) == 0:
        return (0.0, ()) if ncol <= 8 else None
    if ncol == 8:
        return None
    best = None
    for combo, cw in comps.items():
        cnt = Counter(combo)
        rem = list(state)
        ok = True
        for k, n in cnt.items():
            idx = ORDER.index(k)
            if rem[idx] < n:
                ok = False
                break
            rem[idx] -= n
        if not ok:
            continue
        sub = dp(tuple(rem), ncol + 1)
        if sub is None:
            continue
        val = cw + sub[0]
        if best is None or val < best[0]:
            best = (val, (combo,) + sub[1])
    return best


for N in (7, 8, 9):
    # adapt dp for N columns
    @functools.lru_cache(None)
    def dpN(state, ncol):
        if sum(state) == 0:
            return (0.0, ()) if ncol <= N else None
        if ncol == N:
            return None
        best = None
        for combo, cw in comps.items():
            cnt = Counter(combo)
            rem = list(state)
            ok = True
            for k, n in cnt.items():
                idx = ORDER.index(k)
                if rem[idx] < n:
                    ok = False
                    break
                rem[idx] -= n
            if not ok:
                continue
            sub = dpN(tuple(rem), ncol + 1)
            if sub is None:
                continue
            val = cw + sub[0]
            if best is None or val < best[0]:
                best = (val, (combo,) + sub[1])
        return best

    r = dpN(TARGET, 0)
    print(f'\nN={N}: min sum CW = {r[0] if r else None}, limit = 1769.475')
    if r:
        print('  OK' if r[0] <= 1769.475 else '  INFEASIBLE (over limit)')
        for c in r[1]:
            print('   ', ''.join(c), 'CW', max(T[t][0] for t in c))
