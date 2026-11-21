#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线分析 B06-3_CONV2 board.json：U 列结构/本体/焊盘/J理想y/基线指标。纯离线，不碰EDA。"""
import json, re, math, collections, sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-3_CONV2_board.json'

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def padR(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5

b = json.load(open(BOARD, encoding='utf-8'))
comps = b['comps']
Us = [c for c in comps if c['des'].startswith('U')]
print('=== 总览 ===')
print('U:', len(Us), ' layers:', dict(collections.Counter(c['layer'] for c in Us)),
      ' rots:', dict(collections.Counter(c['rot'] for c in Us)))
print('outline:', b['outline'])

# 列聚类: x 相差 < 120mil 视为同列
Us2 = sorted(Us, key=lambda c: c['x'])
cols = []
for c in Us2:
    placed = False
    for col in cols:
        if abs(c['x'] - col['x']) < 120:
            col['items'].append(c)
            # 更新列代表 x 为均值
            col['x'] = sum(i['x'] for i in col['items'])/len(col['items'])
            placed = True
            break
    if not placed:
        cols.append({'x': c['x'], 'items': [c]})
cols.sort(key=lambda col: col['x'])
print('列数:', len(cols))
print('列 x 中心:', [round(col['x'],1) for col in cols])

print('\n=== 每列明细 (列内按 y 从上到下: y 从接近0到更负) ===')
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
j = next((c for c in comps if c['des'].startswith('J')), None)
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}

for ci,col in enumerate(cols):
    items = sorted(col['items'], key=lambda c: -c['y'])  # y 大的(接近0)在上
    print(f"\n-- 列{ci} x≈{col['x']:.1f} n={len(items)} --")
    prev = None
    for c in items:
        L,W = fpLW(c['fp'])
        half = L/2
        jn = set(p['net'] for p in c['pins'] if p['net'] in net_y)
        ideal = sum(net_y[n] for n in jn)/len(jn) if jn else None
        dev = abs(c['y']-ideal) if ideal is not None else None
        gapstr = ''
        if prev is not None:
            gap = abs(c['y']-prev['y']) - half - prev['half']
            gapstr = f'  gap_prev_body={gap:.1f}mil'
        print(f"  {c['des']:7s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c['rot']:3.0f} L={L:6.1f} half={half:6.1f} "
              f"pins={len(c['pins']):2d} idealY={ideal if ideal is None else round(ideal,1)} "
              f"dev={dev if dev is None else round(dev,1)}{gapstr}")
        prev = {'y': c['y'], 'half': half}

# 相邻列焊盘最近 y 错开检查(原板)
print('\n=== 原板相邻列焊盘 y 重叠概览(用于换列参考) ===')
for ci in range(len(cols)-1):
    a=cols[ci]; bb=cols[ci+1]
    print(f"  列{ci}(x{a['x']:.0f},n{len(a['items'])}) <-> 列{ci+1}(x{bb['x']:.0f},n{len(bb['items'])}) Δx={bb['x']-a['x']:.0f}")

# J 信息
print('\n=== J ===')
print('J des=',j['des'],'x=',j['x'],'y=',j['y'],'pins=',len(j['pins']))
for p in sorted(j['pins'], key=lambda p:-p['y'])[:40]:
    print(f"  n={p['n']:>3s} y={p['y']:8.1f} net={p['net']}")

# 固定对象基线
print('\n=== 固定对象基线 ===')
fixed_pref = ('J','LED','Q','R','RP')
fix = [c for c in comps if c['des'].startswith(fixed_pref) and not c['des'].startswith('U')]
print('fixed count:', len(fix))
for c in comps:
    if c['des'].startswith('LED'):
        print(f"  {c['des']:14s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c['rot']:3.0f} layer={c['layer']} pins={len(c['pins'])}")
