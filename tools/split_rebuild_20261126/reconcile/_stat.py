#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, math, glob, os
from collections import defaultdict, Counter

A = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'

def load(n):
    p = os.path.join(A, n)
    if not os.path.exists(p):
        return None
    return json.load(open(p, encoding='utf-8'))

# 各版本 plan 规模
print('=== plans ===')
for f in sorted(glob.glob(os.path.join(A, 'b1_grid_plan_v*.json')) + glob.glob(os.path.join(A, 'b1_full_plan.json'))):
    try:
        d = json.load(open(f, encoding='utf-8'))
    except Exception as e:
        print(os.path.basename(f), 'ERR', e); continue
    nets = len(d)
    segs = sum(len(e.get('lines', [])) for e in d)
    vias = sum(len(e.get('vias', [])) for e in d)
    fail = sum(1 for e in d if e.get('failed'))
    ly = Counter(s.get('Layer') for e in d for s in e.get('lines', []))
    print(f'{os.path.basename(f):34s} nets={nets:4d} segs={segs:5d} vias={vias:4d} failed={fail:3d} layers={dict(sorted(ly.items()))}')

# reports
print('\n=== reports ===')
for f in sorted(glob.glob(os.path.join(A, 'b1_grid_route_report*.json'))):
    d = json.load(open(f, encoding='utf-8'))
    print(f'{os.path.basename(f):34s} plan_nets={d.get("plan_nets")} seed={d.get("seed_nets")} failed={len(d.get("failed") or [])} elapsed={d.get("elapsed")}')

# 清空后的板子
d = load('b1_after_clear.json')
if d:
    comps = d.get('components') or []
    pads = [p for c in comps for p in c.get('pads', [])]
    nets = defaultdict(list)
    for c in comps:
        for p in c.get('pads', []):
            if p.get('net'):
                nets[p['net']].append((c['designator'], p.get('padNumber') or p.get('pad'), p.get('layer')))

    def short(n):
        return n.split('/')[-1]

    named = Counter(short(n) for n in nets)
    print('\n=== board after clear ===')
    print('components', len(comps), 'pads', len(pads), 'nets', len(nets))
    print('copperLayers', d.get('copperLayers'), 'outline', (d.get('outline') or {}).get('width') if isinstance(d.get('outline'), dict) else d.get('outline'))
    print('routedLines', d.get('routedLines'))
    power = {'GND', '+5V', '+VLED'}
    sig = {n: p for n, p in nets.items() if short(n) not in power and len(p) >= 2}
    print('signal nets(>=2pins)', len(sig), 'seg-length total approx')
    layers = Counter()
    for n, p in sig.items():
        for ref, pad, L in p:
            layers[L] += 1
    print('pad layers', dict(sorted(layers.items(), key=lambda kv: str(kv[0]))))
    # 每个网的层分布
    smd_only = 0; th_only = 0; mixed = 0
    for n, p in sig.items():
        ls = set(x[2] for x in p)
        if ls == {2}: smd_only += 1
        elif ls == {12}: th_only += 1
        else: mixed += 1
    print('nets SMD-only/TH-only/mixed:', smd_only, th_only, mixed)
