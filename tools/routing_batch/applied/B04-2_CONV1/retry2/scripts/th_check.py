#!/usr/bin/env python3
"""TH-only pad clearance evaluator with baseline regression gating.

Only through-hole pads (dump layer 12) are considered, matching the DRC rule
"TH Pad to TH Pad". Compares the candidate plan against the baseline violation set
so pre-existing LED/Q/R/SMD overlaps don't pollute the verdict.
"""
import json, sys, math
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

DUMP = sys.argv[1]
PLAN = sys.argv[2] if len(sys.argv) > 2 else None
G = float(sys.argv[3]) if len(sys.argv) > 3 else 5.984
dump = json.load(open(DUMP, encoding='utf-8'))
plan = json.load(open(PLAN, encoding='utf-8')) if PLAN and PLAN != '-' else {'cols': {}}
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0
TH_LAYERS = {12}

def shift_of(c):
    if not c['designator'].startswith('U'):
        return 0.0, 0.0
    d = plan['cols'].get(str(int(round(c['x']/5.0)*5)), {})
    return d.get('dx', 0.0), d.get('dy', 0.0)

def build(dx_apply=True):
    out = []
    for c in dump['components']:
        dx, dy = shift_of(c) if dx_apply else (0.0, 0.0)
        for p in c.get('pads') or []:
            if p.get('layer') not in TH_LAYERS:
                continue
            g = geom(p)
            if g[0] == 'rect':
                g = ('rect', g[1]+dx, g[2]+dy, g[3], g[4]); r = max(g[3], g[4])/2
            else:
                g = ('stad', g[1]+dx, g[2]+dy, g[3], g[4], g[5]); r = max(g[3], g[4])/2 + g[5]
            out.append(dict(g=g, des=c['designator'], net=p.get('net') or '', num=p['padNumber'], r=r))
    return out

def mk(g):
    if g[0] == 'rect': return {'width': g[3], 'height': g[4], 'x': g[1], 'y': g[2], 'shape': ['RECT']}
    return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1], 'y': g[2], 'shape': ['OVAL']}

def gb(g):
    if g[0] == 'rect': hw, hh = g[3]/2, g[4]/2
    else: hw, hh = g[3]/2+g[5], g[4]/2+g[5]
    return g[1]-hw, g[2]-hh, g[1]+hw, g[2]+hh

def violations(pads, thr):
    pads = sorted(pads, key=lambda a: a['g'][1])
    res = []
    N = len(pads)
    for i in range(N):
        a = pads[i]; ax, ay, ar = a['g'][1], a['g'][2], a['r']
        for j in range(i+1, N):
            b = pads[j]
            if b['g'][1] - ax > ar+b['r']+thr+2: break
            if abs(b['g'][2]-ay) > ar+b['r']+thr+2: continue
            if a['net'] and a['net'] == b['net']: continue
            if math.hypot(b['g'][1]-ax, b['g'][2]-ay) > ar+b['r']+thr+2: continue
            g = gap_mil(mk(a['g']), mk(b['g']))
            if g < thr:
                res.append((round(g,3), a['des'], a['num'], b['des'], b['num']))
    return res

base = violations(build(False), G)
cand = violations(build(True), G)
bset = {tuple(sorted(((v[1], v[2]), (v[3], v[4])))) for v in base}
cset = {tuple(sorted(((v[1], v[2]), (v[3], v[4])))) for v in cand}
new = cset - bset
fixed = bset - cset
print('TH pads: %d ; G=%.3f mil' % (len(build(True)), G))
print('baseline violations: %d' % len(base))
print('candidate violations: %d  (new: %d, fixed: %d)' % (len(cand), len(new), len(fixed)))
if new:
    print('  NEW violations (must be 0):')
    for v in cand:
        k = tuple(sorted(((v[1], v[2]), (v[3], v[4]))))
        if k in new: print('    %.3f  %s.%s <-> %s.%s' % v)
else:
    print('  NEW violations: none')

# bounds regression vs baseline
def outside(dx_apply):
    pads_o = []; body_o = []
    for c in dump['components']:
        dx, dy = shift_of(c) if dx_apply else (0.0, 0.0)
        for p in c.get('pads') or []:
            g = geom(p)
            if g[0] == 'rect': hw, hh = g[3]/2, g[4]/2
            else: hw, hh = g[3]/2+g[5], g[4]/2+g[5]
            for xx, yy in ((g[1]+dx-hw, g[2]+dy-hh), (g[1]+dx+hw, g[2]+dy+hh)):
                if xx < BX0+EDGE or xx > BX1-EDGE or yy < BY0+EDGE or yy > BY1-EDGE:
                    pads_o.append(c['designator'])
        bb = c['bbox']
        if bb['minX']+dx < BX0 or bb['maxX']+dx > BX1 or bb['minY']+dy < BY0 or bb['maxY']+dy > BY1:
            body_o.append(c['designator'])
    return pads_o, body_o
b0 = outside(False); b1 = outside(True)
newp = set(b1[0]) - set(b0[0]); newb = set(b1[1]) - set(b0[1])
print('pads-outside: baseline %d -> candidate %d (new: %s)' % (len(b0[0]), len(b1[0]), sorted(newp) or 'none'))
print('bodies-outside: baseline %d -> candidate %d (new: %s)' % (len(b0[1]), len(b1[1]), sorted(newb) or 'none'))
