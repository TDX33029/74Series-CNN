#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, io, sys
from collections import defaultdict
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
d = json.load(io.open(A + r'\b1_model.json', encoding='utf-8'))

nets = defaultdict(list)
for c in d['components']:
    for p in c['pads']:
        n = p['net']
        if n:
            nets[n].append((c['designator'], p['padNumber'], p['x'], p['y'], p['layer']))

print('=== J1 pads ===')
j1 = [(p['padNumber'], p['x'], p['y'], p['net'], p['shape']) for c in d['components']
      if c['designator'] == 'J1' for p in c['pads']]
j1.sort(key=lambda t: int(t[0]))
for t in j1:
    print('  pin %-3s x=%6.1f y=%7.1f  %-40s %s' % (t[0], t[1], t[2], (t[3] or '-')[:40], t[4][0]))

print('\n=== nets with >=4 pads ===')
for n, ps in sorted(nets.items(), key=lambda kv: -len(kv[1])):
    if len(ps) >= 4:
        print(' %-42s %d pads' % (n[:42], len(ps)))
        for x in ps:
            print('     %-7s pin%-3s %8.1f %8.1f  %s' % (x[0], x[1], x[2], x[3], 'TH' if x[4] == 12 else 'SMD'))

print('\n=== CLK ===')
for x in nets['CLK']:
    print('  ', x)
