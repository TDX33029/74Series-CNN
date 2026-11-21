#!/usr/bin/env python3
"""快速评估 layout.json 的 pin_deviation 总和与 wire_span 总和(与官方工具同算法)。"""
import json,sys,collections
board=json.load(open(sys.argv[1],encoding='utf-8'))
layout=json.load(open(sys.argv[2],encoding='utf-8'))
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
# 纯平移(rot 不变)
for c in board['comps']:
    if c['des'] in layout:
        v=layout[c['des']]; dx=v['x']-c['x']; dy=v['y']-c['y']
        for p in c['pins']: p['x']+=dx; p['y']+=dy
        c['x']+=dx; c['y']+=dy
comps=board['comps']
j=next(c for c in comps if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(x)/len(x) for n,x in net_y.items()}
tot=0;cnt=0
for c in comps:
    if not c['des'].startswith('U'):continue
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    if not ns:continue
    ideal=sum(net_y[n] for n in ns)/len(ns)
    tot+=abs(c['y']-ideal);cnt+=1
net_pts=collections.defaultdict(list)
for c in comps:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP: net_pts[p['net']].append((p['x'],p['y']))
ws=0
for n,pts in net_pts.items():
    if len(pts)<2:continue
    xs=[a[0] for a in pts];ys=[a[1] for a in pts]
    ws+=(max(xs)-min(xs))+(max(ys)-min(ys))
print(f'PIN={tot:.0f} AVG={tot/cnt:.0f} WIRE={ws:.0f}')
