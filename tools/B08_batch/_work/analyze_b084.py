#!/usr/bin/env python3
"""Offline structural analysis of B08-4_FC1 board.json. Read-only."""
import json, sys, re
from collections import Counter, defaultdict

path = sys.argv[1]
b = json.load(open(path, encoding='utf-8'))
print('keys:', list(b.keys()))
print('uuid:', b.get('uuid'))
print('outline:', b.get('outline'))
comps = b['comps']
print('total comps:', len(comps))

def kind(des):
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    if des.startswith('U'): return 'U'
    if des.startswith('J'): return 'J'
    return 'OTHER'

cnt = Counter(kind(c['des']) for c in comps)
print('kind counts:', dict(cnt))

# footprint / layer / rot group stats per kind
for k in ['U','LED','Q','R','RP','J']:
    cs=[c for c in comps if kind(c['des'])==k]
    if not cs: continue
    layers=Counter(c.get('layer') for c in cs)
    rots=Counter(c.get('rot') for c in cs)
    xs=sorted(set(round(float(c['x']),1) for c in cs))
    ys=sorted(float(c['y']) for c in cs)
    print(f'--- {k}: n={len(cs)} layers={dict(layers)} rots={dict(rots)}')
    print(f'    x range [{min(xs)},{max(xs)}] distinct_x_count={len(xs)} y range [{min(ys):.0f},{max(ys):.0f}]')
    print(f'    fp sample: {[(c["des"],c.get("fp")) for c in cs[:3]]}')

# U detail
print('\n=== U list (des, fp, x, y, rot, layer, npins) ===')
for c in sorted([c for c in comps if kind(c['des'])=='U'], key=lambda c:c['des']):
    print(f'{c["des"]:10s} {c.get("fp",""):22s} x={float(c["x"]):8.1f} y={float(c["y"]):9.1f} rot={c.get("rot")} L={c.get("layer")} pins={len(c.get("pins",[]))}')

print('\n=== LED list ===')
for c in sorted([c for c in comps if kind(c['des'])=='LED'], key=lambda c:c['des']):
    print(f'{c["des"]:28s} x={float(c["x"]):8.1f} y={float(c["y"]):9.1f} rot={c.get("rot")} L={c.get("layer")} pins={len(c.get("pins",[]))}')

print('\n=== Q list ===')
for c in sorted([c for c in comps if kind(c['des'])=='Q'], key=lambda c:c['des']):
    print(f'{c["des"]:10s} {c.get("fp",""):22s} x={float(c["x"]):8.1f} y={float(c["y"]):9.1f} rot={c.get("rot")} L={c.get("layer")} pins={len(c.get("pins",[]))}')

print('\n=== R list ===')
for c in sorted([c for c in comps if kind(c['des'])=='R'], key=lambda c:c['des']):
    print(f'{c["des"]:10s} {c.get("fp",""):22s} x={float(c["x"]):8.1f} y={float(c["y"]):9.1f} rot={c.get("rot")} L={c.get("layer")} pins={len(c.get("pins",[]))}')

print('\n=== RP / J list ===')
for c in sorted([c for c in comps if kind(c['des']) in ('RP','J')], key=lambda c:c['des']):
    print(f'{c["des"]:10s} {c.get("fp",""):22s} x={float(c["x"]):8.1f} y={float(c["y"]):9.1f} rot={c.get("rot")} L={c.get("layer")} pins={len(c.get("pins",[]))}')

# pad geometry samples for LED/Q/R/RP/U
print('\n=== pin/pad samples ===')
for k in ['U','LED','Q','R','RP','J']:
    cs=[c for c in comps if kind(c['des'])==k]
    if not cs: continue
    c=cs[0]
    print(f'--- {k} {c["des"]} center=({c["x"]},{c["y"]}) rot={c.get("rot")}')
    for p in c.get('pins',[])[:8]:
        print('   ', {kk:p.get(kk) for kk in ('number','x','y','net','pad','rotation','rot')})
