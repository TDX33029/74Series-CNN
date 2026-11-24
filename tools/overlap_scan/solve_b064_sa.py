#!/usr/bin/env python3
"""PCB28(B06-4) 列装箱：模拟退火，能量=超载*1000+位移。"""
import json
import math
import random

GAP = 6.0
COLS = [
    ('COL0', 450.0, 3237.0), ('COL1', 865.0, 3237.0), ('COL2', 1265.0, 3237.0),
    ('COL3', 1667.7, 2685.0), ('COL5', 2085.2, 2685.0), ('COL6', 2512.7, 3237.0),
    ('COL7', 3078.0, 3237.0),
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
B = len(COLS)


def loads(assign):
    s = [0.0] * B
    cnt = [0] * B
    for i in range(N):
        b = assign[i]
        s[b] += CHIPS[i][1]
        cnt[b] += 1
    return [s[b] + GAP * (cnt[b] - 1) if cnt[b] else 0.0 for b in range(B)]


def energy(assign):
    L = loads(assign)
    ex = sum(max(0.0, L[b] - COLS[b][2]) for b in range(B))
    moved = sum(1 for i in range(N) if assign[i] != CHIPS[i][2])
    dist = sum(abs(COLS[assign[i]][1] - COLS[CHIPS[i][2]][1]) / 100.0 for i in range(N))
    mv = 200.0 * moved + dist
    return ex * 1000.0 + mv, ex, mv


def main():
    random.seed(7)
    best = None
    for restart in range(60):
        assign = [CHIPS[i][2] for i in range(N)]
        # 随机初始化若干片
        for _ in range(random.randint(0, 6)):
            i = random.randrange(N)
            assign[i] = random.randrange(B)
        E, ex, mv = energy(assign)
        T = 400.0
        for it in range(40000):
            i = random.randrange(N)
            if random.random() < 0.75:
                b_old = assign[i]
                b_new = random.randrange(B)
                if b_new == b_old:
                    continue
                assign[i] = b_new
                E2, ex2, mv2 = energy(assign)
                if E2 <= E or random.random() < math.exp(-(E2 - E) / T):
                    E, ex, mv = E2, ex2, mv2
                else:
                    assign[i] = b_old
            else:
                i2 = random.randrange(N)
                if i2 == i:
                    continue
                assign[i], assign[i2] = assign[i2], assign[i]
                E2, ex2, mv2 = energy(assign)
                if E2 <= E or random.random() < math.exp(-(E2 - E) / T):
                    E, ex, mv = E2, ex2, mv2
                else:
                    assign[i], assign[i2] = assign[i2], assign[i]
            T *= 0.9997
            if ex == 0 and (best is None or mv < best[0]):
                best = (mv, list(assign))
                print(f'restart{restart} it{it} feasible mv={mv}', flush=True)
                break
    if not best:
        print('no feasible found')
        print('best energy', energy(assign))
        return
    mv, assign = best
    print('BEST mv', mv)
    bins = [[i for i in range(N) if assign[i] == b] for b in range(B)]
    for b, (nm, x, h) in enumerate(COLS):
        mem = bins[b]
        print(f'  {nm} x{x}: n={len(mem)} load={loads(assign)[b]:.1f}/{h:.0f} '
              f'{[(CHIPS[i][0], CHIPS[i][2]) for i in mem]}')
    json.dump({'assign': assign, 'cols': [c[0] for c in COLS],
               'chips': [c[0] for c in CHIPS]},
              open('tools/overlap_scan/b06_4_assign.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
