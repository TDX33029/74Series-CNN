#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 几何普查：焊盘形状/旋转/层/网络拓扑。"""
import json, io, sys, math
from collections import defaultdict, Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
d = json.load(io.open(A + r'\b1_model.json', encoding='utf-8'))

shape_types = Counter()
rot_vals = Counter()
hole_types = Counter()
pad_net_layer = Counter()

nets = defaultdict(list)
for c in d['components']:
    for p in c['pads']:
        sh = p['shape']
        shape_types[sh[0] if sh else 'NONE'] += 1
        rot_vals[p.get('rotation')] += 1
        if p.get('hole'):
            hole_types[p['hole'][0]] += 1
        pad_net_layer[(p['layer'], 'TH' if p['layer'] == 12 else 'SMD')] += 1
        n = p['net']
        if n:
            nets[n].append((c['designator'], p['padNumber'], p['x'], p['y'],
                            p['layer'], p['width'], p['height'], p['shape'], p.get('hole')))

print('shape types   :', dict(shape_types))
print('pad rotations :', dict(rot_vals))
print('hole types    :', dict(hole_types))
print('layer/side    :', dict(pad_net_layer))

# shape dims sample per type
seen = {}
for c in d['components']:
    for p in c['pads']:
        k = p['shape'][0]
        if k not in seen:
            seen[k] = (c['designator'], p['padNumber'], p['shape'], p.get('hole'), p.get('rotation'))

print('\n--- one sample per shape type ---')
for k, v in seen.items():
    print(' ', k, v)

# net classification
POWER = {'GND', '+5V', '+VLED'}
smd_nets, th_nets = [], []
for n, ps in nets.items():
    if n in POWER:
        continue
    if any(x[4] != 12 for x in ps):
        smd_nets.append(n)
    else:
        th_nets.append(n)
print('\nnets touching SMD(bottom):', len(smd_nets))
print('nets all-TH            :', len(th_nets))

# which components
comp_of = defaultdict(set)
for n, ps in nets.items():
    for x in ps:
        comp_of[n].add(x[0][:3].rstrip('0123456789'))

def cls(n):
    cs = comp_of[n]
    if cs <= {'LED', 'Q', 'R'}:
        return 'LEDDRV'
    if 'J' in cs:
        return 'J1'
    return 'IC'

by = Counter(cls(n) for n in nets if n not in POWER)
print('\nnet class (non-power):', dict(by))

print('\n--- LEDDRV nets (sample 12) ---')
cnt = 0
for n in sorted(nets):
    if n in POWER or cls(n) != 'LEDDRV':
        continue
    if cnt < 12:
        print(' ', n)
        for x in nets[n]:
            print('     ', x[0], x[1], 'x=%.1f y=%.1f' % (x[2], x[3]),
                  'TH' if x[4] == 12 else 'SMD', x[5], x[6], x[7][0])
    cnt += 1
print('  total LEDDRV nets:', cnt)

print('\n--- nets by pad count and class ---')
c2 = Counter((cls(n), len(nets[n])) for n in nets if n not in POWER)
for k in sorted(c2):
    print('  ', k, c2[k])

# how many nets touch each SMD component
smd_des = Counter()
for n in smd_nets:
    for x in nets[n]:
        if x[4] != 12:
            smd_des[x[0]] += 1
print('\nSMD pads involved in non-power nets per designator (first 10):',
      dict(list(sorted(smd_des.items()))[:10]))

# power net pad counts
print('\n--- power nets ---')
for p in sorted(POWER):
    ps = nets.get(p, [])
    print(' ', p, len(ps), 'pads;',
          'TH', sum(1 for x in ps if x[4] == 12),
          'SMD', sum(1 for x in ps if x[4] != 12))
