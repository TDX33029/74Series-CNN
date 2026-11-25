#!/usr/bin/env python3
"""Pad extent = center +- width/2 (x), +- height/2 (y) [dump fields are world-oriented].
Validate against DRC distances."""
import json, sys, collections
dump = json.load(open(sys.argv[1], encoding='utf-8'))
rows = json.load(open(sys.argv[2], encoding='utf-8'))
pads = {}
for c in dump['components']:
    for p in c.get('pads') or []:
        pads[p['primitiveId']] = (c['designator'], p)
MM = 25.4
def ext(p):
    w = float(p['width']); h = float(p['height'])
    return (p['x']-w/2, p['y']-h/2, p['x']+w/2, p['y']+h/2)
def gap(a, b):
    dx = max(a[0]-b[2], b[0]-a[2]); dy = max(a[1]-b[3], b[1]-a[3])
    if dx < 0 and dy < 0: return -min(-dx, -dy)
    if dx < 0: return dy
    if dy < 0: return dx
    return (dx*dx+dy*dy)**0.5
ok=bad=0; diffs=[]
for r in rows:
    ids=r['objs']
    if ids[0] not in pads or ids[1] not in pads: continue
    g = gap(ext(pads[ids[0]][1]), ext(pads[ids[1]][1]))/MM
    if abs(g-r['dist'])<0.0035: ok+=1
    else: bad+=1; diffs.append((round(g,4), round(r['dist'],4), r['d1'],r['p1'],r['d2'],r['p2']))
print('calib2: ok=%d bad=%d'%(ok,bad))
for d in diffs[:12]: print('  model=%.4f drc=%.4f %s.%s/%s.%s'%d)
