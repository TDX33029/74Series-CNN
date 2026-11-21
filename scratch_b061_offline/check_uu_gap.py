#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立复核 sim_dump 中所有同层(layer1) U-U 不同网络焊盘的真实净距。
gap = 中心距 - r1 - r2, r = max(pad[1],pad[2])/2 (与 strict_check_all 同口径)。
用法: python -I check_uu_gap.py <sim_dump.json>
"""
import json, sys, math

dump = json.load(open(sys.argv[1], encoding='utf-8'))
pads = []
for c in dump['comps']:
    if not c['des'].startswith('U') or c.get('layer') != 1:
        continue
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des']))

best = []
cnt = 0
for i in range(len(pads)):
    x1, y1, r1, n1, d1 = pads[i]
    for j in range(i + 1, len(pads)):
        x2, y2, r2, n2, d2 = pads[j]
        if d1 == d2:
            continue
        if n1 and n2 and n1 == n2:
            continue
        g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
        cnt += 1
        best.append((g, d1, d2))
best.sort()
print(f'U-U 同层不同net焊盘对总数: {cnt}')
print(f'最小净距 = {best[0][0]:.4f} mil  ({best[0][1]} <-> {best[0][2]})')
print('最差 10 对:')
for g, a, b in best[:10]:
    print(f'  {g:8.3f}  {a:<8s} <-> {b}')
sys.exit(0 if best[0][0] >= 10.0 else 1)
