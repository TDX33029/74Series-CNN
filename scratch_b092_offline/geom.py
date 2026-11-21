#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计算各封装焊盘的真实半宽/半长（rot90 后），用于列间距与本体堆叠规划。"""
import json, re, collections

b = json.load(open('tools/B09_batch/data/B09-2_FC2_board.json', encoding='utf-8'))
CS = {c['des']: c for c in b['comps']}
U = [d for d in CS if d.startswith('U')]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def pr(p):
    pa = p.get('pad') or []
    return (max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5)

print('%-46s %5s %8s %8s %9s %9s %9s' % ('fp','cnt','L','W','padHW','padHL','bodyHW'))
agg = collections.defaultdict(list)
for d in U:
    agg[CS[d]['fp']].append(d)
for fp, ds in agg.items():
    c = CS[ds[0]]
    # rot90 后: 焊盘 x 偏移 = -(原 y 偏移), y 偏移 = (原 x 偏移)
    dxs = [-(p['y']-c['y']) for p in c['pins']]
    dys = [(p['x']-c['x']) for p in c['pins']]
    rs = [pr(p) for p in c['pins']]
    padhw = max(abs(v) for v in dxs) + max(rs)
    padhl = max(abs(v) for v in dys) + max(rs)
    L, Wd = fpLW(fp)
    print('%-46s %5d %8.1f %8.1f %9.2f %9.2f %9.2f' % (fp[:46],len(ds),L,Wd,padhw,padhl,Wd/2))
