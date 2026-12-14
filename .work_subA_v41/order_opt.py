#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ordering optimiser for the 26 connectors.

Objectives (lexicographic): minimise  maxSeam (max #nets crossing a channel),
then minimise crossings (== sum of net spans == totalSpan), then maxSpan.
Reports the Pareto candidates found.
"""
import json, random, math, sys

S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
P = json.load(open('.work_conn_20261213/plan/pads_new_layout.json', encoding='utf-8'))
POWER = {'GND', '+5V', '+VLED'}
CONN = sorted([d for d in P if d.startswith('J')], key=lambda d: min(q['x'] for q in P[d]['pads']))
nets = [n for n in S if n not in POWER and len(S[n]) >= 2]
touch = {n: {e['conn'] for e in S[n]} for n in nets}
print('nets', len(nets), 'connectors', len(CONN))

def metrics(order):
    pos = {c: i for i, c in enumerate(order)}
    tot = 0
    mx = 0
    cut = [0] * (len(order) - 1)
    for n in nets:
        idx = [pos[c] for c in touch[n]]
        lo, hi = min(idx), max(idx)
        tot += hi - lo
        mx = max(mx, hi - lo)
        for k in range(lo, hi):
            cut[k] += 1
    return tot, max(cut), mx, cut

cur = metrics(CONN)
print('current: crossings %d maxSeam %d maxSpan %d' % (cur[0], cur[1], cur[2]))

def score(order):
    t, ms, mx, _ = metrics(order)
    return (ms, t, mx)

# ---- SA with lexicographic acceptance via scalarisation (big weight on maxSeam)
def sa(seed, iters, w=10 ** 6):
    random.seed(seed)
    best = list(CONN)
    bs = score(best)
    cur_s = bs
    for it in range(iters):
        temp = max(0.3, 6.0 * (1.0 - it / iters))
        a = list(best)
        r = random.random()
        if r < 0.45:
            i, j = random.sample(range(len(a)), 2)
            a[i], a[j] = a[j], a[i]
        elif r < 0.9:
            i, j = random.sample(range(len(a)), 2)
            x = a.pop(i)
            a.insert(j, x)
        else:
            i, j, k = random.sample(range(len(a)), 3)
            seg = a[i:j]
            random.shuffle(seg)
            a[i:j] = seg
        s = score(a)
        d = (s[0] * w + s[1]) - (cur_s[0] * w + cur_s[1])
        if d < 0 or random.random() < math.exp(-d / (temp * w)):
            cur_s = s
            if s < bs:
                best, bs = a, s
    return best, bs

best_all = None
for seed in range(6):
    b, bs = sa(seed, 40000 if seed else 80000)
    print('seed %d -> maxSeam %d crossings %d maxSpan %d' % (seed, bs[0], bs[1], bs[2]), flush=True)
    if best_all is None or bs < best_all[1]:
        best_all = (b, bs)
order, sc = best_all
t, ms, mx, cut = metrics(order)
print('\nBEST: maxSeam %d, crossings %d, maxSpan %d' % (ms, t, mx))
print('order:', ' '.join(order))
print('cut:', cut)
json.dump({'order': order, 'crossings': t, 'maxSeam': ms, 'maxSpan': mx,
           'current': CONN, 'cur_crossings': cur[0], 'cur_maxSeam': cur[1], 'cur_maxSpan': cur[2]},
          open('.work_subA_v41/order_best.json', 'w'), ensure_ascii=False)
