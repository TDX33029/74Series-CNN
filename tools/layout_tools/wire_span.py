#!/usr/bin/env python3
"""更真实的走线质量: 每个网络的布线长度≈其所有成员焊盘的(x跨度+y跨度), 求和。
对比不同布局的总网络跨度。LED网络($内部名)按其 LED/Q/R 成员算。
"""
import json,sys,collections

dump=json.load(open(sys.argv[1],encoding='utf-8'))
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
net_pts=collections.defaultdict(list)
for c in dump['comps']:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net_pts[p['net']].append((p['x'],p['y']))

total=0;big=[]
for n,pts in net_pts.items():
    if len(pts)<2:continue
    xs=[p[0] for p in pts];ys=[p[1] for p in pts]
    span=(max(xs)-min(xs))+(max(ys)-min(ys))
    total+=span
    big.append((span,n,len(pts)))
big.sort(reverse=True)
print(f'总网络布线跨度(越小越好) = {total:.0f}, 网络数={len(big)}')
print('跨度最大的 15 个网络:')
for s,n,k in big[:15]:
    print(f'  {s:8.0f}  {n[:50]:50s} {k}点')
