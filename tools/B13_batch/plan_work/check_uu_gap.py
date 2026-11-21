#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立核对同层 U-U 焊盘最小净距: gap = 中心距 - r1 - r2 (r=max(pad[1],pad[2])/2)。
用法: python -I check_uu_gap.py <sim_dump.json>
"""
import json, sys, math

d = json.load(open(sys.argv[1], encoding='utf-8'))
pads = []
for c in d['comps']:
    if not c.get('des', '').startswith('U'):
        continue
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
best = []
for i in range(len(pads)):
    x1, y1, r1, n1, d1, l1 = pads[i]
    for j in range(i + 1, len(pads)):
        x2, y2, r2, n2, d2, l2 = pads[j]
        if d1 == d2 or l1 != l2:
            continue
        if n1 and n2 and n1 == n2:
            continue
        g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
        best.append((g, d1, d2, n1, n2, x1, y1, x2, y2))
best.sort()
print('同层(layer1) 不同net U-U 焊盘对数 =', len(best))
print('最小净距 top10:')
for g, a, b, n1, n2, x1, y1, x2, y2 in best[:10]:
    print('  %8.4f mil  %s(%s) <-> %s(%s)  (%.1f,%.1f)-(%.1f,%.1f)' %
          (g, a, n1, b, n2, x1, y1, x2, y2))
mg = best[0][0] if best else float('inf')
print('最小净距 = %.4f mil (>=10 即 PASS): %s' % (mg, 'PASS' if mg >= 10 else 'FAIL'))
sys.exit(0 if mg >= 10 else 1)
