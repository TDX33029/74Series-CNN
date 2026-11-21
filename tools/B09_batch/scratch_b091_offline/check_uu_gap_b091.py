#!/usr/bin/env python3
"""独立核对 sim_dump 中所有同层(layer1)不同 net 的 U-U 焊盘真实净距。"""
import json, sys, math
d = json.load(open(sys.argv[1], encoding='utf-8'))
pads = []
for c in d['comps']:
    des = c['des']
    if not des.startswith('U') or c.get('layer') != 1:
        continue
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', des))
pairs = 0
worst = []
for i in range(len(pads)):
    x1, y1, r1, n1, d1 = pads[i]
    for j in range(i + 1, len(pads)):
        x2, y2, r2, n2, d2 = pads[j]
        if d1 == d2:
            continue
        if n1 and n2 and n1 == n2:
            continue
        g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
        pairs += 1
        worst.append((g, d1, d2))
worst.sort()
print('U 焊盘总数(同层) =', len(pads))
print('U-U 同层不同net焊盘对总数 =', pairs)
print('最小净距 = %.4f mil  (%s <-> %s)' % (worst[0][0], worst[0][1], worst[0][2]))
print('最差 10 对:')
for g, a, b in worst[:10]:
    print('  %8.4f  %-8s <-> %-8s' % (g, a, b))
print('判定: %s (目标 >=10 mil)' % ('PASS' if worst[0][0] >= 10.0 else 'FAIL'))
sys.exit(0 if worst[0][0] >= 10.0 else 1)
