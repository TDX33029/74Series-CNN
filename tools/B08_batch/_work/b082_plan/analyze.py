#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线解析 B08-2_FC1 board.json，输出紧凑清单，供布局规划使用。"""
import json, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
B = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B08_batch\data\B08-2_FC1_board.json', encoding='utf-8'))
comps = B['comps']

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def cls(des):
    if des.startswith('J'): return 'J'
    if des.startswith('RP'): return 'RP'
    if des.startswith('R'): return 'R'
    if des.startswith('Q'): return 'Q'
    if des.startswith('LED'): return 'LED'
    if des.startswith('U'): return 'U'
    return 'OTHER'

groups = {}
for c in comps:
    groups.setdefault(cls(c['des']), []).append(c)

for k in ['U','LED','Q','R','RP','J','OTHER']:
    if k in groups:
        print(f'=== {k} count={len(groups[k])} ===')

print('\n===== U 清单 (des fp L/W origx origy rot layer npins nets) =====')
for c in sorted(groups.get('U', []), key=lambda z: z['des']):
    L, W = fpLW(c.get('fp'))
    nets = [p.get('net','') for p in c.get('pins',[])]
    uniq = []
    for n in nets:
        if n and n not in uniq: uniq.append(n)
    print(f"{c['des']:8s} fp={c.get('fp','')} L={L} W={W} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} npin={len(c.get('pins',[]))} nets={uniq}")

print('\n===== LED 清单 =====')
for c in sorted(groups.get('LED', []), key=lambda z: z['des']):
    nets = [p.get('net','') for p in c.get('pins',[])]
    print(f"{c['des']:32s} fp={c.get('fp','')} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} nets={nets}")

print('\n===== Q 清单 =====')
for c in sorted(groups.get('Q', []), key=lambda z: z['des']):
    nets = [p.get('net','') for p in c.get('pins',[])]
    print(f"{c['des']:10s} fp={c.get('fp','')} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} nets={nets}")

print('\n===== R 清单 =====')
for c in sorted(groups.get('R', []), key=lambda z: z['des']):
    nets = [p.get('net','') for p in c.get('pins',[])]
    print(f"{c['des']:10s} fp={c.get('fp','')} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} nets={nets}")

print('\n===== RP 清单 =====')
for c in sorted(groups.get('RP', []), key=lambda z: z['des']):
    nets = [p.get('net','') for p in c.get('pins',[])]
    print(f"{c['des']:10s} fp={c.get('fp','')} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} nets={nets}")

print('\n===== J 清单 =====')
for c in groups.get('J', []):
    print(f"{c['des']:10s} fp={c.get('fp','')} xy=({c['x']:.1f},{c['y']:.1f}) rot={c['rot']} lay={c['layer']} npin={len(c.get('pins',[]))}")

print('\n===== pin 结构样例 (第一个U, 第一个LED, 第一个Q, 第一个R) =====')
for k in ['U','LED','Q','R']:
    c = groups[k][0]
    print(k, c['des'], json.dumps(c.get('pins',[])[:4], ensure_ascii=False))
