#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对比 141 个信号网与历史计划覆盖情况。"""
import json, math, os
from collections import defaultdict

A = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
LAYERS = [1, 2, 15, 16, 17, 18]

d = json.load(open(os.path.join(A, 'b1_dump_20261201.json'), encoding='utf-8'))
nets = defaultdict(list)
for c in d['components']:
    for p in c['pads']:
        p = dict(p); p['ref'] = c['designator']; p['pad'] = p.get('padNumber') or p.get('pad')
        if p.get('net'):
            nets[p['net']].append(p)

def short(n): return n.split('/')[-1]
power = {'GND', '+5V', '+VLED'}
sig = {n: p for n, p in nets.items() if short(n) not in power and len(p) >= 2}
print('信号网(>=2脚):', len(sig))

def pset(name):
    p = os.path.join(A, name)
    if not os.path.exists(p): return None
    j = json.load(open(p, encoding='utf-8'))
    out = {}
    for e in j:
        if e.get('net'):
            out[e['net']] = (len(e.get('lines', [])), len(e.get('vias', [])))
    return out

for nm in ['b1_grid_plan_v7.json', 'b1_grid_plan_v11_viainpad.json', 'b1_full_plan.json', 'b1_grid_plan_v4.json']:
    s = pset(nm)
    if s is None:
        print(nm, 'missing'); continue
    covered = set(s) & set(sig)
    missing = set(sig) - set(s)
    print(f'{nm:32s} 覆盖 {len(covered):3d}/{len(sig)}  缺 {len(missing)}')

v7 = pset('b1_grid_plan_v7.json'); v11 = pset('b1_grid_plan_v11_viainpad.json')
miss7 = set(sig) - set(v7)
print('\nV7 缺的网:')
for n in sorted(miss7):
    pins = sig[n]
    print(' ', short(n), [(p['ref'], p['pad'], p['layer'], round(p['x'], 1), round(p['y'], 1)) for p in pins])
print('  其中 v11 有:', sorted(short(n) for n in (miss7 & set(v11))))
print('  v11 全部网:', sorted(short(n) for n in v11))
print('  v7∩v11:', sorted(short(n) for n in (set(v7) & set(v11))))
