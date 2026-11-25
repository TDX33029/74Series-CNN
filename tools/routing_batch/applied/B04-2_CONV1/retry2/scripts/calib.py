#!/usr/bin/env python3
"""Verify pad bbox model (x+-w/2, y+-h/2) against DRC-reported distances."""
import json, sys, collections
dump = json.load(open(sys.argv[1], encoding='utf-8'))
rows = json.load(open(sys.argv[2], encoding='utf-8'))
pads = {}
for c in dump['components']:
    for p in c.get('pads') or []:
        pads[p['primitiveId']] = (c['designator'], p)
MM = 25.4
def extent(p):
    w = float(p.get('width') or 0); h = float(p.get('height') or 0)
    return p['x']-w/2, p['y']-h/2, p['x']+w/2, p['y']+h/2
def gap(a, b):
    dx = max(a[0]-b[2], b[0]-a[2]); dy = max(a[1]-b[3], b[1]-a[3])
    if dx < 0 and dy < 0: return -min(-dx, -dy)
    if dx < 0: return dy
    if dy < 0: return dx
    return (dx*dx+dy*dy)**0.5
ok = bad = miss = 0
diffs = []
for r in rows:
    ids = r.get('objs') or []
    if len(ids) != 2 or ids[0] not in pads or ids[1] not in pads:
        miss += 1; continue
    a = extent(pads[ids[0]][1]); b = extent(pads[ids[1]][1])
    g = gap(a, b) / MM
    if abs(g - r['dist']) < 0.002: ok += 1
    else:
        bad += 1; diffs.append((round(g,4), round(r['dist'],4), pads[ids[0]][0], pads[ids[1]][0]))
print('model check: ok=%d bad=%d missing=%d' % (ok, bad, miss))
for d in diffs[:10]: print('  model=%.4f drc=%.4f %s/%s' % d)
