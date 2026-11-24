#!/usr/bin/env python3
"""Offline schema/geometry self-check and statistics for plan.json."""
import json
import math
import os
import sys
from collections import Counter

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(D, '..', '..', '..', '..'))
plan = json.load(open(os.path.join(D, 'plan.json'), encoding='utf-8'))
needs = json.load(open(os.path.join(D, 'needs.json'), encoding='utf-8'))
dump = json.load(open(os.path.join(ROOT, 'tools', 'routing_batch', 'data',
                                   'B10-1_ARGMAX.json'), encoding='utf-8'))
bbox = dump['outline']['bbox']
errs = []
if not isinstance(plan, list):
    errs.append('plan top-level is not a list')
    sys.exit(1)
names = [e.get('net') for e in plan]
if len(names) != len(set(names)):
    errs.append('duplicate net entries in plan')
needset = set(needs)
powers = {'GND', '+5V', '+VLED'}
h = v = d45 = other = 0
other_ex = []
length = 0.0
layers = Counter()
lines_total = vias_total = 0
for e in plan:
    n = e.get('net')
    if n not in needset:
        errs.append('net not in needs: %s' % n)
    if n in powers:
        errs.append('power net in plan: %s' % n)
    if set(e.keys()) < {'net', 'width', 'lines', 'vias', 'failed'}:
        errs.append('missing keys in entry %s' % n)
    if e.get('width') != 10:
        errs.append('bad width in %s' % n)
    if e.get('failed') is not False:
        errs.append('failed flag not false in %s' % n)
    for ln in e.get('lines', []):
        lines_total += 1
        l = ln.get('Layer')
        if not isinstance(l, int) or not 0 <= l <= 5:
            errs.append('bad layer %r in %s' % (l, n))
        else:
            layers[l] += 1
        for k in ('X1', 'Y1', 'X2', 'Y2'):
            q = ln.get(k)
            if not isinstance(q, (int, float)):
                errs.append('bad coord %s in %s' % (k, n))
            else:
                lo, hi = (bbox['minX'], bbox['maxX']) if k[0] == 'X' else (bbox['minY'], bbox['maxY'])
                if not (lo - 0.01 <= q <= hi + 0.01):
                    errs.append('coord out of bbox %s=%s in %s' % (k, q, n))
        dx = abs(ln['X2'] - ln['X1'])
        dy = abs(ln['Y2'] - ln['Y1'])
        length += math.hypot(dx, dy)
        if dx < 0.01 or dy < 0.01:
            h += 1
        elif abs(dx - dy) < 0.51:  # 5 mil grid: 45 deg segments are (5k,5k)
            d45 += 1
        else:
            other += 1
            if len(other_ex) < 10:
                other_ex.append((n, ln))
    for xy in e.get('vias', []):
        vias_total += 1
        if not isinstance(xy, list) or len(xy) != 2:
            errs.append('bad via in %s' % n)
            continue
        if not (bbox['minX'] - 0.01 <= xy[0] <= bbox['maxX'] + 0.01 and
                bbox['minY'] - 0.01 <= xy[1] <= bbox['maxY'] + 0.01):
            errs.append('via out of bbox in %s' % n)
missing = [n for n in needs if n not in set(names)]
stats = {
    'bbox': bbox,
    'targets': len(needs),
    'routed': len(names),
    'failed': len(missing),
    'failed_nets': missing,
    'lines': lines_total,
    'vias': vias_total,
    'length_mil': round(length, 1),
    'h': h, 'v45': d45, 'other': other,
    'angle_ok_pct': round(100.0 * (h + d45) / lines_total, 2) if lines_total else 100.0,
    'layers': dict(sorted(layers.items())),
    'errors': errs,
    'other_examples': other_ex,
}
json.dump(stats, open(os.path.join(D, '_stats.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1)[:8000])
print('SELF-CHECK', 'PASS' if not errs else 'FAIL(%d)' % len(errs))
