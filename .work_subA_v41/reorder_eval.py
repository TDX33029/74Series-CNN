#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Evaluate whether re-ordering the 26 connectors could beat the current layout.

Objective: each net touches a set of connectors (exactly one pin per connector).
With connectors placed on a 1-D row of uniform pitch, the horizontal span of a net
is (max index - min index) * pitch, so minimising the sum of index spans minimises
the trunk length; minimising the max channel cut (cutwidth) reduces channel congestion.
"""
import json, random, math, sys

S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
P = json.load(open('.work_conn_20261213/plan/pads_new_layout.json', encoding='utf-8'))
POWER = {'GND', '+5V', '+VLED'}

# current left-to-right order of connectors (by min pad x)
CONN = sorted([d for d in P if d.startswith('J')], key=lambda d: min(q['x'] for q in P[d]['pads']))
XC = {d: min(q['x'] for q in P[d]['pads']) for d in CONN}
print('current left->right order (%d):' % len(CONN))
print('  ' + ' '.join(CONN))
pitch = (XC[CONN[-1]] - XC[CONN[0]]) / (len(CONN) - 1)
print('  pitch %.3f mil' % pitch)

nets = [n for n in S if n not in POWER and len(S[n]) >= 2]
touch = {}
for n in nets:
    cs = {e['conn'] for e in S[n]}
    touch[n] = cs

def metrics(order):
    pos = {c: i for i, c in enumerate(order)}
    tot = 0
    cut = [0] * (len(order) - 1)
    for n in nets:
        idx = [pos[c] for c in touch[n]]
        lo, hi = min(idx), max(idx)
        tot += hi - lo
        for k in range(lo, hi):
            cut[k] += 1
    return tot, max(cut), sum(cut), cut

cur_order = CONN
cur = metrics(cur_order)
print('\nCURRENT: sum(span) %d, max cut %d, sum cut %d' % (cur[0], cur[1], cur[2]))
print('  sum span in mil = %d x %.1f = %.0f mil (%.1f m)' % (cur[0], pitch, cur[0] * pitch, cur[0] * pitch * 0.0254 / 1000))

# objective = sum(span) + w * sum(cut)  (span ~ trunk length, cut ~ channel congestion)
W = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
def score(order):
    t, mc, sc, _ = metrics(order)
    return t + W * sc, t, mc, sc

best = list(cur_order)
bs = score(best)
print('\nstart score %.0f' % bs[0])
random.seed(7)
t0 = bs[0]
for it in range(60000):
    temp = max(0.5, 4000.0 * (1 - it / 60000.0))
    a = list(best)
    i, j = random.sample(range(len(a)), 2)
    if random.random() < 0.5:
        a[i], a[j] = a[j], a[i]
    else:
        x = a.pop(i)
        a.insert(j, x)
    sc = score(a)
    if sc[0] < bs[0] or random.random() < math.exp((bs[0] - sc[0]) / temp):
        best, bs = a, sc
print('optimized (w=%.1f): score %.0f, sum(span) %d, max cut %d, sum cut %d' % (W, bs[0], bs[1], bs[2], bs[3]))
print('  order:')
print('  ' + ' '.join(best))
print('  sum span in mil = %d x %.1f = %.0f mil (%.1f m)  [gain %.1f%%]' % (
    bs[1], pitch, bs[1] * pitch, bs[1] * pitch * 0.0254 / 1000,
    100.0 * (cur[0] - bs[1]) / max(1, cur[0])))
print('  max channel cut %d -> %d (-%.0f%%)' % (cur[1], bs[2] if False else bs[2], 0))
cur_cut = metrics(cur_order)[3]
new_cut = metrics(best)[3]
print('  per-channel cut current:', cur_cut)
print('  per-channel cut optimal:', new_cut)
json.dump({'current': cur_order, 'optimized': best,
           'cur_sum_span': cur[0], 'opt_sum_span': bs[1],
           'cur_cut': cur_cut, 'opt_cut': new_cut, 'pitch': pitch},
          open('.work_subA_v41/reorder_eval.json', 'w'), ensure_ascii=False, indent=1)
