#!/usr/bin/env python3
"""Evaluate a candidate layout plan offline with the validated oracle.

plan JSON: {"cols": {"370": {"dx":..,"dy":..}, ...}}  (dx/dy applied to anchors)
Checks: (1) TH pad-pad clearance vs G, (2) pads inside board, (3) body inside board.
"""
import json, sys, math, collections
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil, mil

DUMP = sys.argv[1]; PLAN = sys.argv[2]
G = float(sys.argv[3]) if len(sys.argv) > 3 else 5.984
dump = json.load(open(DUMP, encoding='utf-8'))
plan = json.load(open(PLAN, encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0

def keyof(c):
    return str(int(round(c['x'] / 5.0) * 5)) if c['designator'].startswith('U') else None

moved = {}
for c in dump['components']:
    k = keyof(c)
    d = plan['cols'].get(k) if k else None
    if d:
        moved[c['designator']] = (d.get('dx', 0.0), d.get('dy', 0.0))

pads = []
for c in dump['components']:
    dx, dy = moved.get(c['designator'], (0.0, 0.0))
    for p in c.get('pads') or []:
        g = geom(p)
        if g[0] == 'rect':
            g = ('rect', g[1]+dx, g[2]+dy, g[3], g[4])
            rr = max(g[3], g[4]) / 2
        else:
            g = ('stad', g[1]+dx, g[2]+dy, g[3], g[4], g[5])
            rr = max(g[3], g[4]) / 2 + g[5]
        pads.append(dict(g=g, des=c['designator'], net=p.get('net') or '', num=p['padNumber'], r=rr))

def mk(g):
    if g[0] == 'rect':
        return {'width': g[3], 'height': g[4], 'x': g[1], 'y': g[2], 'shape': ['RECT']}
    return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1], 'y': g[2], 'shape': ['OVAL']}

pads.sort(key=lambda a: a['g'][1])
viol = []
n = len(pads)
for i in range(n):
    a = pads[i]; ax, ay, ar = a['g'][1], a['g'][2], a['r']
    for j in range(i+1, n):
        b = pads[j]
        if b['g'][1] - ax > ar + b['r'] + G + 2: break
        if abs(b['g'][2]-ay) > ar + b['r'] + G + 2: continue
        if a['net'] and a['net'] == b['net']: continue
        if math.hypot(b['g'][1]-ax, b['g'][2]-ay) > ar + b['r'] + G + 2: continue
        gap = gap_mil(mk(a['g']), mk(b['g']))
        if gap < G:
            viol.append((round(gap,3), a['des'], a['num'], b['des'], b['num']))

print('plan moves %d components in %d columns' % (len(moved), len(plan['cols'])))
print('TH pad violations (<%.3f mil): %d' % (G, len(viol)))
for v in sorted(viol)[:25]: print('   %.3f  %s.%s <-> %s.%s' % v)

# bounds
outp = []; outb = []
for c in dump['components']:
    dx, dy = moved.get(c['designator'], (0.0, 0.0))
    bb = c['bbox']
    for p in c.get('pads') or []:
        g = geom(p)
        hw = g[3]/2 if g[0] == 'rect' else g[3]/2 + g[5]
        hh = g[4]/2 if g[0] == 'rect' else g[4]/2 + g[5]
        for (xx, yy) in ((g[1]+dx-hw, g[2]+dy-hh), (g[1]+dx+hw, g[2]+dy+hh)):
            if xx < BX0+EDGE or xx > BX1-EDGE or yy < BY0+EDGE or yy > BY1-EDGE:
                outp.append((c['designator'], round(xx,1), round(yy,1)))
    if bb['minX']+dx < BX0 or bb['maxX']+dx > BX1 or bb['minY']+dy < BY0 or bb['maxY']+dy > BY1:
        outb.append((c['designator'], round(bb['minX']+dx,1), round(bb['maxX']+dx,1),
                     round(bb['minY']+dy,1), round(bb['maxY']+dy,1)))
print('pads outside 10mil inset: %d' % len(outp))
for o in outp[:10]: print('   ', o)
print('bodies outside board: %d' % len(outb))
for o in outb[:10]: print('   ', o)
