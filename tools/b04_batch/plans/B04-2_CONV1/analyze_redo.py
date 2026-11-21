#!/usr/bin/env python3
"""阶段2重做-离线几何分析：解析逐片本体/焊盘，复核原板严格间隙基线。仅读数据，不碰EDA。"""
import json, math, re, collections, sys

BOARD = 'tools/B04_batch/data/B04-2_CONV1_board.json'
d = json.load(open(BOARD, encoding='utf-8'))
comps = d['comps']

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def padinfo(c):
    out = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        out.append((round(p['x']-c['x'],2), round(p['y']-c['y'],2), r, p.get('net') or ''))
    return out

us = [c for c in comps if c['des'].startswith('U')]
print('=== 25片U逐片几何 ===')
print(f"{'des':8s} {'x':>8s} {'y':>9s} {'rot':>4s} {'L':>7s} {'W':>7s} {'np':>3s} {'fp'}")
for c in us:
    L, W = fpLW(c['fp'])
    print(f"{c['des']:8s} {c['x']:8.1f} {c['y']:9.2f} {c['rot']:4d} {L:7.1f} {W:7.1f} {len(c['pins']):3d} {c['fp']}")

print('\n=== 各列(x)分组 ===')
cols = collections.defaultdict(list)
for c in us:
    cols[round(c['x'],1)].append(c)
for cx in sorted(cols):
    members = sorted(cols[cx], key=lambda c: -c['y'])
    print(f"x={cx}: " + ' '.join(f"{c['des']}@{c['y']:.1f}(L{fpLW(c['fp'])[0]:.0f},W{fpLW(c['fp'])[1]:.0f})" for c in members))

# 严格间隙基线（原板）
pads = []
for c in comps:
    if not c.get('des'): continue
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
viol = []
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1 = pads[i]
    for j in range(i+1, len(pads)):
        x2,y2,r2,n2,d2,l2 = pads[j]
        if d1 == d2 or l1 != l2: continue
        if n1 and n2 and n1 == n2: continue
        gap = math.hypot(x1-x2, y1-y2) - r1 - r2
        if gap < 6.0:
            viol.append((gap, d1, d2))
pair_min = {}
for g, a, b in viol:
    k = tuple(sorted((a,b)))
    pair_min[k] = min(pair_min.get(k, 1e9), g)
print(f'\n=== 原板严格间隙: gap<6mil = {len(pair_min)} 对器件 ===')
for k,g in sorted(pair_min.items(), key=lambda kv: kv[1])[:20]:
    print(f'  {k[0]}<->{k[1]} gap={g:.2f}mil')

# U焊盘外接范围（逐列，x方向）
print('\n=== 每列焊盘x外接范围 & 本体x范围 ===')
for cx in sorted(cols):
    xs=[]; bodyxs=[]
    for c in cols[cx]:
        for ox,oy,r,n in padinfo(c):
            xs.append(c['x']+ox-r); xs.append(c['x']+ox+r)
        L,W=fpLW(c['fp'])
        w = W if abs(c['rot'])%180==90 else L
        bodyxs += [c['x']-w/2, c['x']+w/2]
    print(f"x={cx}: padX=[{min(xs):.1f},{max(xs):.1f}] bodyX=[{min(bodyxs):.1f},{max(bodyxs):.1f}]")
