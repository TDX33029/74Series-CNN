#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 离线分析：从 dump 重建网表、分类、可布性。"""
import json, io, sys, math
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DUMP = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_dump.json'
POWER = {'GND', '+5V', '+VLED'}

d = json.load(io.open(DUMP, encoding='utf-8'))
comps = d['components']

# ---- pads ----
nets = defaultdict(list)   # net -> [(des, padnum, x, y, layer, w, h, shape, hole)]
pads_all = []
for c in comps:
    des = c['designator']
    for p in c.get('pads') or []:
        net = p.get('net') or ''
        rec = dict(des=des, pad=p.get('padNumber'), net=net,
                   x=p['x'], y=p['y'], layer=p['layer'],
                   w=p.get('width'), h=p.get('height'),
                   shape=p.get('shape'), hole=p.get('hole'),
                   comp_layer=c['layer'], rot=c.get('rotation'))
        pads_all.append(rec)
        if net:
            nets[net].append(rec)

print('components', len(comps), 'pads', len(pads_all), 'nets', len(nets))
print()
# ---- classification ----
power_nets = sorted(n for n in nets if n in POWER)
single = sorted(n for n in nets if len(nets[n]) < 2)
signal = sorted(n for n in nets if n not in POWER and len(nets[n]) >= 2)
print('power nets', len(power_nets), power_nets)
print('single-pad nets', len(single))
for n in single:
    ps = nets[n]
    print('   ', n, [(x['des'], x['pad']) for x in ps])
print()
print('signal nets (>=2 pads)', len(signal))

# ---- net size histogram ----
from collections import Counter
hist = Counter(len(nets[n]) for n in signal)
print('net pad-count histogram', dict(sorted(hist.items())))

# ---- layer usage of pads ----
layc = Counter(p['layer'] for p in pads_all)
print('pad layer histogram', dict(sorted(layc.items())))

# ---- component inventory ----
by_layer = Counter(c['layer'] for c in comps)
print('components by layer', dict(by_layer))
kinds = Counter()
for c in comps:
    k = c['designator'][:3].rstrip('0123456789')
    kinds[k] += 1
print('designator prefixes', dict(sorted(kinds.items())))

out = dict(
    components=[dict(designator=c['designator'], name=c.get('name'), device=c.get('device'),
                     layer=c['layer'], x=c['x'], y=c['y'], rotation=c['rotation'],
                     bbox=c['bbox'],
                     pads=[dict(padNumber=p.get('padNumber'), net=p.get('net') or '',
                                x=p['x'], y=p['y'], layer=p['layer'],
                                width=p.get('width'), height=p.get('height'),
                                shape=p.get('shape'), hole=p.get('hole'),
                                rotation=p.get('rotation'))
                           for p in (c.get('pads') or [])])
                for c in comps],
    outline=d['outline'],
    copperLayers=d['copperLayers'],
    rules=d['rules'],
)
with io.open(r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_model.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False)

# net table
net_tbl = []
for n in sorted(nets):
    ps = nets[n]
    xs = [p['x'] for p in ps]; ys = [p['y'] for p in ps]
    net_tbl.append(dict(net=n, count=len(ps),
                        xmin=min(xs), xmax=max(xs), ymin=min(ys), ymax=max(ys),
                        span=math.hypot(max(xs) - min(xs), max(ys) - min(ys)),
                        pins=[f"{p['des']}.{p['pad']}" for p in ps]))
with io.open(r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_nets.json', 'w', encoding='utf-8') as f:
    json.dump(net_tbl, f, ensure_ascii=False, indent=1)

# span stats
spans = sorted((t['span'], t['net'], t['count']) for t in net_tbl if t['net'] not in POWER and t['count'] >= 2)
print()
print('longest signal spans:')
for s, n, c in spans[-12:][::-1]:
    print(f'  {s:8.1f}  {n[:55]:55s} pins={c}')
print('shortest signal spans:')
for s, n, c in spans[:5]:
    print(f'  {s:8.1f}  {n[:55]:55s} pins={c}')
