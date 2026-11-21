#!/usr/bin/env python3
"""B05-1_POOL1 原板几何分析（只读）"""
import json, re, math, collections, sys

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B05_batch\data\B05-1_POOL1_board.json'
d = json.load(open(BOARD, encoding='utf-8'))
comps = d['comps']

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def rmax(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5

print('=== 全部 U 明细 ===')
us = [c for c in comps if c['des'].startswith('U')]
print('U count =', len(us))
print(f"{'des':10s} {'x':>8s} {'y':>10s} {'rot':>4s} {'lay':>3s} {'fp':52s} {'L':>7s} {'W':>7s} {'pins':>4s}")
for c in sorted(us, key=lambda c:(c['x'], -c['y'])):
    L,W = fpLW(c['fp'])
    print(f"{c['des']:10s} {c['x']:8.1f} {c['y']:10.1f} {c.get('rot',0):4.0f} {c.get('layer',0):3d} {c['fp']:52s} {L:7.1f} {W:7.1f} {len(c['pins']):4d}")

print('\n=== 按 x 列分组 (U) ===')
cols = collections.defaultdict(list)
for c in us: cols[round(c['x'],1)].append(c)
for x in sorted(cols):
    lst = sorted(cols[x], key=lambda c:-c['y'])
    print(f"x={x:8.1f} n={len(lst):2d}  y="+','.join(f"{c['y']:.0f}" for c in lst))

print('\n=== 每列相邻 U 本体间隙(原板) ===')
for x in sorted(cols):
    lst = sorted(cols[x], key=lambda c:-c['y'])
    gaps = []
    for a,b in zip(lst, lst[1:]):
        La,_ = fpLW(a['fp']); Lb,_ = fpLW(b['fp'])
        # y向下为负, 上片y较大, 下片y较小; 间隙 = 上片中心y - 下片中心y - (La+Lb)/2
        g = a['y'] - b['y'] - (La+Lb)/2
        gaps.append(g)
    print(f"x={x:8.1f} gaps(mil)=" + ', '.join(f"{g:7.1f}" for g in gaps) + ('  <-- 0紧贴/负重叠' if any(g<=0.5 for g in gaps) else ''))

print('\n=== 列间距 & 跨列焊盘半宽 ===')
xs = sorted(cols)
for a,b in zip(xs, xs[1:]):
    print(f"col {a:.0f} -> {b:.0f}  dx={b-a:.1f}")

print('\n=== 焊盘外沿(逐片 x/y 范围) ===')
for x in sorted(cols):
    for c in sorted(cols[x], key=lambda c:-c['y'])[:2]:
        xs2=[p['x'] for p in c['pins']]; ys2=[p['y'] for p in c['pins']]
        rs=[rmax(p) for p in c['pins']]
        print(f"{c['des']:9s} x[{min(xs2)-max(rs):.0f},{max(xs2)+max(rs):.0f}] y[{min(ys2)-max(rs):.0f},{max(ys2)+max(rs):.0f}] rmax={max(rs):.1f}")

print('\n=== 固定对象统计 ===')
for pref in ['J','LED','Q','R','RP']:
    grp=[c for c in comps if c['des'].startswith(pref) and (pref!='R' or not c['des'].startswith('RP'))]
    print(pref, len(grp), 'layers=',collections.Counter(c.get('layer') for c in grp))

# 排针理想y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in comps if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
print(f'\n=== 排针 {j["des"]} 非电源网络数={len(net_y)} ===')
print('U的排针理想y(按列):')
for x in sorted(cols):
    items=[]
    for c in sorted(cols[x], key=lambda c:-c['y']):
        jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
        ideal=sum(net_y[n] for n in jn)/len(jn) if jn else None
        nconn=len(jn)
        items.append(f"{c['des']}:ideal={ideal:.0f},n={nconn}" if ideal is not None else f"{c['des']}:noJ")
    print(f" x={x:8.0f}: "+' | '.join(items))
