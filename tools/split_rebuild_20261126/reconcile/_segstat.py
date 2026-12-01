#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, math, sys
from collections import Counter
p = sys.argv[1]
d = json.load(open(p, encoding='utf-8'))
for e in d:
    if not e.get('lines'):
        print(e['net'], 'no lines'); continue
    segs = e['lines']
    lens = [math.hypot(s['X2'] - s['X1'], s['Y2'] - s['Y1']) for s in segs]
    ang = Counter()
    for s in segs:
        dx = s['X2'] - s['X1']; dy = s['Y2'] - s['Y1']
        if abs(dx) < 1e-9: ang['V'] += 1
        elif abs(dy) < 1e-9: ang['H'] += 1
        elif abs(abs(dx) - abs(dy)) < 1e-9: ang['45'] += 1
        else: ang['other'] += 1
    print(f'{e["net"]}: segs={len(segs)} layers={sorted(set(s["Layer"] for s in segs))} '
          f'len_total={sum(lens):.0f} min={min(lens):.2f} median={sorted(lens)[len(lens)//2]:.2f} max={max(lens):.2f}')
    print('  angles', dict(ang))
    print('  first 6', [(s['Layer'], round(s['X1'], 1), round(s['Y1'], 1), round(s['X2'], 1), round(s['Y2'], 1)) for s in segs[:6]])
