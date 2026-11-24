#!/usr/bin/env python3
"""PCB28(B06-4) 列装箱：FDD + 局部搜索，找可行且位移最小的分配。"""
import itertools
import json
import random

GAP = 6.0
COLS = [
    ('COL0', 450.0, 3230.0), ('COL1', 865.0, 3230.0), ('COL2', 1265.0, 3230.0),
    ('COL3', 1667.7, 2850.0), ('COL5', 2085.2, 3230.0), ('COL6', 2512.7, 3230.0),
    ('COL7', 3078.0, 3230.0),
]
CHIPS = [
    ('U15012', 759.84, 0), ('U8138', 759.84, 0), ('U8137', 759.84, 0),
    ('U8139', 755.91, 0),
    ('U8134', 1000.0, 1), ('U8135', 1019.69, 1), ('U8136', 1019.69, 1),
    ('U8007', 759.84, 2), ('U8009', 759.84, 2), ('U8011', 759.84, 2),
    ('U8141', 759.84, 2),
    ('U8008', 964.57, 3), ('U8142', 787.4, 3), ('U8010', 964.57, 3),
    ('U8016', 755.91, 4), ('U8019', 787.4, 4), ('U8017', 755.91, 4),
    ('U8018', 755.91, 4),
    ('U8143', 755.91, 5), ('U8155', 755.91, 5), ('U8020', 787.4, 5),
    ('U8148', 1031.5, 5),
    ('U8132', 1456.69, 6), ('U8133', 1456.69, 6),
]
N = len(CHIPS)


def load(lst):
    return sum(CHIPS[i][1] for i in lst) + GAP * (len(lst) - 1)


def valid(bins):
    return all(load(b) <= COLS[k][2] for k, b in enumerate(bins))


def excess(bins):
    return sum(max(0.0, load(b) - COLS[k][2]) for k, b in enumerate(bins))


def energy(assign, bins):
    return excess(bins) * 1000.0 + cost(assign)


def cost(assign):
    return sum(abs(assign[i] - CHIPS[i][2]) for i in range(N))


def solve():
    # 初始：原分配
    assign = [CHIPS[i][2] for i in range(N)]
    bins = [[i for i in range(N) if assign[i] == b] for b in range(len(COLS))]
    print('initial valid?', valid(bins), 'cost', cost(assign))
    # 局部搜索：单移动 / 交换
    improved = True
    while improved:
        improved = False
        E0 = energy(assign, bins)
        # 单移动
        for i in range(N):
            b0 = assign[i]
            for b in range(len(COLS)):
                if b == b0:
                    continue
                if load(bins[b] + [i]) <= COLS[b][2]:
                    # 移出 b0
                    nb0 = [x for x in bins[b0] if x != i]
                    nb = bins[b] + [i]
                    if load(nb0) <= COLS[b0][2]:
                        newassign = assign[:]
                        newassign[i] = b
                        nbins = [list(x) for x in bins]
                        nbins[b0] = nb0
                        nbins[b] = nb
                        if energy(newassign, nbins) < E0:
                            assign = newassign
                            bins[b0] = nb0
                            bins[b] = nb
                            improved = True
                            print('move', CHIPS[i][0], b0, '->', b,
                                  'cost', cost(assign), flush=True)
                            break
            if improved:
                break
        if improved:
            continue
        # 交换
        for i, j in itertools.combinations(range(N), 2):
            bi, bj = assign[i], assign[j]
            if bi == bj:
                continue
            ni = [x for x in bins[bi] if x != i] + [j]
            nj = [x for x in bins[bj] if x != j] + [i]
            if load(ni) <= COLS[bi][2] and load(nj) <= COLS[bj][2]:
                newassign = assign[:]
                newassign[i], newassign[j] = bj, bi
                nbins = [list(x) for x in bins]
                nbins[bi] = ni
                nbins[bj] = nj
                if energy(newassign, nbins) < E0:
                    assign = newassign
                    bins[bi], bins[bj] = ni, nj
                    improved = True
                    print('swap', CHIPS[i][0], CHIPS[j][0], 'cost', cost(assign),
                          flush=True)
                    break
        if not improved:
            # 随机扰动
            for _ in range(3000):
                i, j = random.sample(range(N), 2)
                bi, bj = assign[i], assign[j]
                if bi == bj:
                    continue
                ni = [x for x in bins[bi] if x != i] + [j]
                nj = [x for x in bins[bj] if x != j] + [i]
                if load(ni) <= COLS[bi][2] and load(nj) <= COLS[bj][2]:
                    tmp = assign[:]
                    tmp[i], tmp[j] = bj, bi
                    nbins = [list(x) for x in bins]
                    nbins[bi] = ni
                    nbins[bj] = nj
                    if energy(tmp, nbins) <= E0:
                        assign = tmp
                        bins[bi], bins[bj] = ni, nj
                        improved = True
                        print('kick', cost(assign), flush=True)
                        break
        if not improved:
            break
    return assign, bins


a, b = solve()
print('\nvalid', valid(b), 'cost', cost(a))
for k, (nm, x, h) in enumerate(COLS):
    mem = b[k]
    print(f'  {nm} x{x}: n={len(mem)} load={load(mem):.1f}/{h:.0f} '
          f'chips={[CHIPS[i][0] for i in mem]}')
json.dump({'assign': a, 'cols': [c[0] for c in COLS],
           'chips': [c[0] for c in CHIPS]},
          open('tools/overlap_scan/b06_4_assign.json', 'w'), indent=1)
