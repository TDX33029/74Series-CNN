#!/usr/bin/env python3
"""Joint (dx, dy) chain solver for B04-2, with the DRC-validated pad oracle.

state per column: dy (from a fine grid) -> minimal cumulative dx achieving the
target gap on every boundary so far. Final feasibility adds the fixed LED wall.
"""
import json, sys, math
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

DUMP = sys.argv[1]
G = float(sys.argv[2])
OUT = sys.argv[3]
dump = json.load(open(DUMP, encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0

def rec(p, dx=0.0, dy=0.0):
    g = geom(p)
    if g[0] == 'rect':
        g = ('rect', g[1]+dx, g[2]+dy, g[3], g[4]); r = max(g[3], g[4])/2
    else:
        g = ('stad', g[1]+dx, g[2]+dy, g[3], g[4], g[5]); r = max(g[3], g[4])/2 + g[5]
    return dict(g=g, net=p.get('net') or '', num=p['padNumber'], r=r)

def mk(g):
    if g[0] == 'rect': return {'width': g[3], 'height': g[4], 'x': g[1], 'y': g[2], 'shape': ['RECT']}
    return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1], 'y': g[2], 'shape': ['OVAL']}

def gbounds(g):
    if g[0] == 'rect': hw, hh = g[3]/2, g[4]/2
    else: hw, hh = g[3]/2+g[5], g[4]/2+g[5]
    return g[1]-hw, g[2]-hh, g[1]+hw, g[2]+hh

comps = dump['components']
cols = {}
for c in comps:
    if c['designator'].startswith('U'):
        cols.setdefault(int(round(c['x']/5.0)*5), []).append(c)
keys = sorted(cols)

def cpad(k, dx=0.0, dy=0.0):
    return [rec(p, dx, dy) for c in cols[k] for p in (c.get('pads') or [])]
Jp = [rec(p) for c in comps if c['designator'].startswith('J') for p in (c.get('pads') or [])]
LEDp = [rec(p) for c in comps if c['designator'].startswith('LED') for p in (c.get('pads') or [])]

def mingap(A, B):
    best = 1e9
    Bl = [(b['g'], b['net'], b['r']) for b in B]
    for a in A:
        ga, na, ra = a['g'], a['net'], a['r']
        for gb, nb, rb in Bl:
            if na and na == nb: continue
            if abs(gb[1]-ga[1]) > ra+rb+G+40: continue
            if abs(gb[2]-ga[2]) > ra+rb+G+40: continue
            v = gap_mil(mk(ga), mk(gb))
            if v < best: best = v
    return best

def need(A, B, lo=-400.0, hi=400.0):
    """minimal dx applied to B so min gap(A,B) >= G (dx may be negative)"""
    def ok(dx): return mingap(A, [dict(p, g=('rect', p['g'][1]+dx, p['g'][2], p['g'][3], p['g'][4])) if p['g'][0]=='rect'
                                    else ('stad', p['g'][1]+dx, p['g'][2], p['g'][3], p['g'][4], p['g'][5]) for p in B]) >= G
    if ok(lo): return lo
    if not ok(hi): return None
    for _ in range(26):
        mid = (lo+hi)/2
        if ok(mid): hi = mid
        else: lo = mid
    return hi

def y_limits(k):
    ps = cpad(k)
    lo = min(gbounds(p['g'])[1] for p in ps); hi = max(gbounds(p['g'])[3] for p in ps)
    blo = min(c['bbox']['minY'] for c in cols[k]); bhi = max(c['bbox']['maxY'] for c in cols[k])
    return max(BY0+EDGE-lo, BY0-blo), min(BY1-EDGE-hi, BY1-bhi)

# candidate dy grid: 0.5 mil resolution inside legal range
opts = {}
for k in keys:
    a, b = y_limits(k)
    vals = [round(v*0.5, 1) for v in range(int(math.floor(a*2)), int(math.ceil(b*2))+1)]
    if 0.0 not in vals: vals.append(0.0)
    opts[k] = sorted(vals)
    print('col %5d legal dy [%+8.2f, %+7.2f] n_opts=%d' % (k, a, b, len(vals)))

INF = 1e18
dp = {}
for dy in opts[keys[0]]:
    nd = need(Jp, cpad(keys[0], 0, dy))
    if nd is not None:
        dp[dy] = (nd, [nd])
print('init states', len(dp))
for i in range(1, len(keys)):
    kp, k = keys[i-1], keys[i]
    ndp = {}
    # x_limits for column k: pads within edge
    ps = cpad(k)
    xlo = min(gbounds(p['g'])[0] for p in ps); xhi = max(gbounds(p['g'])[2] for p in ps)
    dxmin = BX0+EDGE-xlo; dxmax = BX1-EDGE-xhi
    for dy in opts[k]:
        B = cpad(k, 0, dy)
        bb = None; bp = None
        for dyp, (cost, path) in dp.items():
            A = cpad(kp, 0, dyp)
            nd = need(A, B)
            if nd is None: continue
            v = cost + nd
            if bb is None or v < bb:
                bb = v; bp = path + [nd]
        if bp is None: continue
        if not (dxmin <= bb <= dxmax): continue
        ndp[dy] = (bb, bp)
    dp = ndp
    print('  col %5d -> %d states, best dx %s' % (k, len(dp), min(v[0] for v in dp.values()) if dp else None))
    if not dp:
        print('  DEAD END'); break

# final wall: LED fixed
LED_left = min(gbounds(p['g'])[0] for p in LEDp)
res = []
kL = keys[-1]
for dy, (cost, path) in dp.items():
    ps = cpad(kL, 0, dy)
    xhi = max(gbounds(p['g'])[2] for p in ps)
    if xhi + cost + G <= LED_left + 0.001:
        res.append((cost, dy, path, LED_left - (xhi+cost)))
res.sort()
if not res:
    print('INFEASIBLE at G=%.2f (LED wall)' % G)
    # report best overflow
    best = min(dp.items(), key=lambda kv: kv[1][0])
    ps = cpad(kL, 0, best[0]); xhi = max(gbounds(p['g'])[2] for p in ps)
    print('  best overflow = %.2f mil' % (xhi + best[1][0] + G - LED_left))
    sys.exit(2)
cost, dyL, path, slack = res[0]
print('\nFEASIBLE G=%.2f : final dx=%.2f, LED slack=%.2f' % (G, cost, slack))
plan = {'target': G, 'cols': {}}
for i, k in enumerate(keys):
    plan['cols'][str(k)] = dict(dx=round(path[i], 4), dy=float(0))
print('  (dx cumulative per column):')
for i, k in enumerate(keys):
    print('    col %5d dx=%+8.3f' % (k, path[i]))
print('  dy path:')
print('    (dy chosen per col is in dp path — recomputing)')
json.dump(plan, open(OUT, 'w'), indent=1)
