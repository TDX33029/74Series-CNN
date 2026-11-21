#!/usr/bin/env python3
"""离线分析 B06-3_CONV2 board.json 几何：U封装/焊盘/板框/固定对象；原板TH-SMD最小间隙。"""
import json, sys, math, re
from collections import defaultdict

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B06_batch\data\B06-3_CONV2_board.json'
b = json.load(open(BOARD, encoding='utf-8'))

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

comps = [c for c in b['comps'] if c.get('des')]
print('总器件', len(comps), 'allPads', len(b.get('allPads', [])))
# 板框
for o in b.get('outline', []):
    if o.get('polygon'):
        print('outline polygon', o['polygon'], 'layer', o.get('layer'))

# 分组
grp = defaultdict(list)
for c in comps:
    des = c['des']
    k = 'U' if des.startswith('U') else ('J' if des.startswith('J') and not des.startswith('LED') else
        ('LED' if des.startswith('LED') else ('Q' if des.startswith('Q') else
        ('RP' if des.startswith('RP') else ('R' if des.startswith('R') else 'OTHER')))))
    grp[k].append(c)
for k in grp:
    print(k, len(grp[k]))

# U 明细
print('\n=== U 明细 (fp L/W mil, 焊盘相对中心偏移, pad尺寸) ===')
us = sorted(grp['U'], key=lambda c: (c['x'], c['y']))
for c in us:
    L, W = fpLW(c.get('fp'))
    pins = c.get('pins', [])
    xs = sorted(set(round(p['x']-c['x'],1) for p in pins))
    ys = sorted(set(round(p['y']-c['y'],1) for p in pins))
    padsz = sorted(set(tuple(p.get('pad') or []) for p in pins))
    maxr = max((max((p.get('pad') or [0,0,0])[1], (p.get('pad') or [0,0,0])[2])/2 for p in pins), default=0)
    print(f"{c['des']:8s} x={c['x']:8.2f} y={c['y']:9.2f} rot={c['rot']:3} L={L:7.1f} W={W:6.1f} "
          f"pinDX={xs} maxr={maxr:.2f} padSZ={padsz[:2]} pins={len(pins)}")

# 统计每种 footprint 的 U
print('\n=== footprint 汇总 ===')
fpcnt = defaultdict(list)
for c in us:
    fpcnt[c['fp']].append(c['des'])
for fp, ds in sorted(fpcnt.items()):
    L, W = fpLW(fp)
    print(f"n={len(ds):2d} L={L} W={W} {fp} -> {sorted(ds)}")

# TH-SMD 最小间隙（原板）
pads = []
for c in comps:
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
th = [p for p in pads if p[5] == 1 and p[4].startswith('U')]
smd = [p for p in pads if p[5] == 2 and p[4].startswith(('Q','R'))]
best = []
for a in th:
    for bb in smd:
        if a[3] and bb[3] and a[3] == bb[3]:
            continue
        g = math.hypot(a[0]-bb[0], a[1]-bb[1]) - a[2] - bb[2]
        best.append((g, a[4], bb[4], round(a[0],1), round(a[1],1), round(bb[0],1), round(bb[1],1)))
best.sort()
print('\n=== 原板 TH-SMD xy外沿间隙 最小10 ===')
for g, a, bb, ax, ay, bx, by in best[:10]:
    print(f'  {a}({ax},{ay}) <-> {bb}({bx},{by}) gap={g:.2f}')
print('原板 TH-SMD 真实重叠(gap<0)对数', sum(1 for g,*_ in best if g < 0))
