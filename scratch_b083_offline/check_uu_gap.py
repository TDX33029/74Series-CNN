#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立核对：从 sim_dump.json 直接读取所有 U 的焊盘(已按rot旋转后的实测坐标)，
计算同层(layer1)不同 net 的 U-U 焊盘对最小净距 d-r1-r2。纯离线。"""
import json, sys, math

path = sys.argv[1] if len(sys.argv) > 1 else 'tools/B08_batch/plans/B08-3_FC1/sim_dump.json'
d = json.load(open(path, encoding='utf-8'))
pads = []
for c in d['comps']:
    if not c['des'].startswith('U'):
        continue
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
best = (1e18, None, None, None)
allg = []
for i in range(len(pads)):
    x1, y1, r1, n1, d1, l1 = pads[i]
    for j in range(i + 1, len(pads)):
        x2, y2, r2, n2, d2, l2 = pads[j]
        if d1 == d2 or l1 != l2:
            continue
        if n1 and n2 and n1 == n2:
            continue
        g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
        allg.append((g, d1, d2))
        if g < best[0]:
            best = (g, d1, d2, (x1, y1, x2, y2))
allg.sort()
print('U-U 同层不同net焊盘对总数:', len(allg))
print('最小净距 = %.4f mil  (%s <-> %s)' % (best[0], best[1], best[2]))
print('最差 10 对:')
for g, a, b in allg[:10]:
    print('  %7.3f  %-8s <-> %-8s' % (g, a, b))
sys.exit(0 if best[0] >= 10.0 else 1)
