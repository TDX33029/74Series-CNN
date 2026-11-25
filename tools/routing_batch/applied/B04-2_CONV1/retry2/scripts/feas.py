#!/usr/bin/env python3
"""Feasibility: can X translation fix the 2.5 mil gaps? And what per-column Y range is legal?"""
import json, sys
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import mil

dump = json.load(open(sys.argv[1], encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0

def pad_x(p): return p['x'] - mil(p['width'])/2, p['x'] + mil(p['width'])/2
def pad_y(p): return p['y'] - mil(p['height'])/2, p['y'] + mil(p['height'])/2

comps = dump['components']
cols = {}
for c in comps:
    if c['designator'].startswith('U'):
        cols.setdefault(round(c['x']/5.0)*5, []).append(c)
print('== per-column Y legal shift range (pads need %.0f mil edge) ==' % EDGE)
for k in sorted(cols):
    up = min(pad_y(p)[1] for c in cols[k] for p in c['pads'])      # highest pad top
    dn = max(pad_y(p)[0] for c in cols[k] for p in c['pads'])      # lowest pad bottom
    bodyup = max(c['bbox']['maxY'] for c in cols[k]); bodydn = min(c['bbox']['minY'] for c in cols[k])
    # shift up limited by pad edge AND body top
    maxup = min(BY1-EDGE-up, BY1-bodyup)
    maxdn = max(BY0+EDGE-dn, BY0-bodydn)   # negative
    print('  col %5d  up<=%+7.2f  down>=%+7.2f   (body %.2f..%.2f)' % (k, maxup, maxdn, bodydn, bodyup))

print('\n== X slack (must equal ~0 if layout is X-saturated) ==')
J = [c for c in comps if c['designator'].startswith('J')]
LED = [c for c in comps if c['designator'].startswith('LED')]
jr = max(pad_x(p)[1] for c in J for p in c['pads'])
ll = min(pad_x(p)[0] for c in LED for p in c['pads'])
spans = []
for k in sorted(cols):
    lo = min(pad_x(p)[0] for c in cols[k] for p in c['pads'])
    hi = max(pad_x(p)[1] for c in cols[k] for p in c['pads'])
    spans.append(hi-lo)
print('  J right edge %.2f, LED left edge %.2f, usable %.2f' % (jr, ll, ll-jr))
print('  sum of 8 column spans %.2f -> slack for 9 gaps: %.2f (%.2f each)' % (
    sum(spans), ll-jr-sum(spans), (ll-jr-sum(spans))/9))
print('  DRC needs 5.984 per gap -> needs %.2f ; deficit %.2f mil' % (
    9*5.984, 9*5.984-(ll-jr-sum(spans))))
