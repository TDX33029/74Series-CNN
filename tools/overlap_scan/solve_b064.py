#!/usr/bin/env python3
"""PCB28(B06-4) 列装箱求解：把 24 片竖放芯片分配到 7 个 x 列，满足列内总长+间隙<=列高。

列高: COL3 受 U8140(横放, y-2980, 本体顶 -2850) 限制为 2850；其余 3230（板顶0~板底-3233）。
间隙: 本体间隙 6 mil。
目标: 最小化总位移（按列号差的权重），输出可行解。
"""
import json
import sys

GAP = 6.0
# 列: (名称, x, 列高上限)
COLS = [
    ('COL0', 450.0, 3230.0),
    ('COL1', 865.0, 3230.0),
    ('COL2', 1265.0, 3230.0),
    ('COL3', 1667.7, 2850.0),
    ('COL5', 2085.2, 3230.0),
    ('COL6', 2512.7, 3230.0),
    ('COL7', 3078.0, 3230.0),
]

CHIPS = [
    # (des, 本体长, 当前列索引)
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


def feasible_load(items_len):
    n = len(items_len)
    return sum(items_len) + GAP * (n - 1)


def main():
    n = len(CHIPS)
    order = sorted(range(n), key=lambda i: -CHIPS[i][1])
    H = [c[2] for c in COLS]
    bins = [[] for _ in COLS]
    best = {'cost': 10 ** 9, 'assign': None}
    # 先用贪心可行解做上界
    best['cost'] = 10 ** 9

    def dfs(k, assign, cost):
        if k == n:
            if cost < best['cost']:
                best['cost'] = cost
                best['assign'] = list(assign)
                print(f'  found cost={cost}', flush=True)
            return
        if cost >= best['cost']:
            return
        i = order[k]
        L = CHIPS[i][1]
        tried = set()
        # 优先当前列，其次相邻列
        cand = sorted(range(len(COLS)),
                      key=lambda b: (abs(b - CHIPS[i][2]), b))
        for b in cand:
            key = (round(feasible_load([CHIPS[j][1] for j in bins[b]] + [L]), 1))
            if key in tried:
                continue
            if feasible_load([CHIPS[j][1] for j in bins[b]] + [L]) <= H[b]:
                tried.add(key)
                bins[b].append(i)
                assign[i] = b
                dfs(k + 1, assign, cost + abs(b - CHIPS[i][2]))
                bins[b].pop()
        assign[i] = None

    assign = [None] * n
    # 初始上界：保持原样（不可行则无穷）
    orig = [CHIPS[i][2] for i in range(n)]
    ok = all(feasible_load([CHIPS[j][1] for j in range(n) if orig[j] == b]) <= H[b]
             for b in range(len(COLS)))
    if ok:
        best['cost'] = 0
        best['assign'] = orig
        print('original assignment feasible')
    else:
        print('original infeasible, searching...')
        dfs(0, assign, 0)
    if best['assign'] is None:
        print('NO FEASIBLE ASSIGNMENT')
        return
    print('best cost', best['cost'])
    for b, (name, x, h) in enumerate(COLS):
        mem = [CHIPS[i][0] for i in range(n) if best['assign'][i] == b]
        lens = [CHIPS[i][1] for i in range(n) if best['assign'][i] == b]
        tot = feasible_load(lens) if lens else 0
        moved = [CHIPS[i][0] for i in range(n)
                 if best['assign'][i] == b and CHIPS[i][2] != b]
        print(f'  {name} x{x}: n={len(mem)} load={tot:.1f}/{h:.0f} '
              f'movedIn={moved}')
    json.dump({'assign': best['assign'],
               'cols': [c[0] for c in COLS],
               'chips': [c[0] for c in CHIPS]},
              open('tools/overlap_scan/b06_4_assign.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
