#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出 sim_dump 中所有同层 gap<6mil 的焊盘对（按器件对分组）以及越界项。"""
import json, sys, math
from collections import Counter
d = json.load(open(sys.argv[1], encoding='utf-8'))
pads = []
for c in d['comps']:
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
cnt = Counter()
detail = {}
for i in range(len(pads)):
    x1, y1, r1, n1, d1, l1 = pads[i]
    for j in range(i + 1, len(pads)):
        x2, y2, r2, n2, d2, l2 = pads[j]
        if d1 == d2 or l1 != l2:
            continue
        if n1 and n2 and n1 == n2:
            continue
        g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
        if g < 6.0:
            k = tuple(sorted((d1, d2)))
            cnt[k] += 1
            detail.setdefault(k, g)
            detail[k] = min(detail[k], g)
print('=== 同层 gap<6mil 器件对分组 ===')
for k, c in cnt.most_common():
    print('  %-24s %3d 对  最小gap=%8.3f' % ('%s<->%s' % k, c, detail[k]))
print('总对数=', sum(cnt.values()))
