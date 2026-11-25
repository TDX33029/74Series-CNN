#!/usr/bin/env python3
"""DP search over per-column Y offsets (no X change) using the DRC-validated oracle.

Chain: J20302 -> col370 -> 760 -> 1130 -> 1485 -> 2005 -> 2695 -> 3220 -> 3585 -> LED
Cost: number of pad pairs below G (primary), sum of deficits (secondary), sum|dy| (tertiary).
Constraints: pads >= 10 mil from board edge; bodies must not get closer to the edge
than they already are.
"""
import json, sys, math, itertools
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

DUMP = sys.argv[1]
G = float(sys.argv[2]) if len(sys.argv) > 2 else 6.5
OUT = sys.argv[3] if len(sys.argv) > 3 else 'dyplan.json'
dump = json.load(open(DUMP, encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0

def rec(p, dx=0.0, dy=0.0):
    g = geom(p)
    if g[0] == 'rect':
        g = ('rect', g[1]+dx, g[2]+dy, g[3], g[4]); r = max(g[3], g[4])/2
    else:
        g = ('stad', g[1]+dx, g[2]+dy, g[3], g[4], g[5]); r = max(g[3], g[4])/2 + g[5]
    return dict(g=g, net=p.get('net') or '', des='', num=p['padNumber'], r=r)

def mk(g):
    if g[0] == 'rect': return {'width': g[3], 'height': g[4], 'x': g[1], 'y': g[2], 'shape': ['RECT']}
    return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1], 'y': g[2], 'shape': ['OVAL']}

def bounds(g):
    if g[0] == 'rect':
        hw, hh = g[3]/2, g[4]/2
    else:
        hw, hh = g[3]/2+g[5], g[4]/2+g[5]
    return g[1]-hw, g[2]-hh, g[1]+hw, g[2]+hh

comps = dump['components']
cols = {}
for c in comps:
    if c['designator'].startswith('U'):
        cols.setdefault(int(round(c['x']/5.0)*5), []).append(c)
keys = sorted(cols)

def col_pads(k, dy=0.0):
    out = []
    for c in cols[k]:
        for p in c.get('pads') or []:
            r = rec(p, 0, dy); r['des'] = c['designator']; out.append(r)
    return out

J = [rec(p) for c in comps if c['designator'].startswith('J') for p in (c.get('pads') or [])]
LED = [rec(p) for c in comps if c['designator'].startswith('LED') for p in (c.get('pads') or [])]

def pair_eval(A, B):
    """returns (n_bad, deficit, min_gap)"""
    nbad = 0; defi = 0.0; mn = 1e9
    Bs = [(b['g'], b['net'], b['r']) for b in B]
    for a in A:
        ga, na, ra = a['g'], a['net'], a['r']
        ax, ay = ga[1], ga[2]
        for gb, nb, rb in Bs:
            if na and na == nb: continue
            if abs(gb[1]-ax) > ra+rb+G+40: continue
            if abs(gb[2]-ay) > ra+rb+G+40: continue
            g = gap_mil(mk(ga), mk(gb))
            if g < mn: mn = g
            if g < G:
                nbad += 1; defi += (G-g)
    return nbad, defi, mn

# allowed dy per column
def allowed_dy(k):
    pads = [rec(p) for c in cols[k] for p in (c.get('pads') or [])]
    bbmin = min(bounds(p['g'])[1] for p in pads); bbmax = max(bounds(p['g'])[3] for p in pads)
    body_lo = min(c['bbox']['minY'] for c in cols[k]); body_hi = max(c['bbox']['maxY'] for c in cols[k])
    up_pad = (BY1-EDGE) - bbmax; dn_pad = (BY0+EDGE) - bbmin
    # body: keep inside, or if already outside don't worsen
    up_body = BY1 - body_hi
    dn_body = BY0 - body_lo
    lo = max(dn_pad, dn_body); hi = min(up_pad, up_body)
    if lo > hi:   # already cannot satisfy; allow non-worsening only
        exist_lo = max(dn_pad, -1e9); exist_hi = min(up_pad, 1e9)
        lo, hi = exist_lo, exist_hi
    grid = [v for v in range(-80, 41, 5) if lo <= v <= hi]
    if 0.0 not in grid: grid.append(0.0)
    return sorted(set(grid)), (lo, hi)

ranges = {}
opts = {}
for k in keys:
    gd, rng = allowed_dy(k)
    ranges[k] = rng; opts[k] = gd
    print('col %5d  legal dy [%+7.2f,%+7.2f]  options %s' % (k, rng[0], rng[1], gd))

print('\nDP search, G=%.3f ...' % G)
INF = (1e9, 1e18, 1e18)
dp = {}
for i, dy in enumerate(opts[keys[0]]):
    nb, df, mn = pair_eval(J, col_pads(keys[0], dy))
    dp[i] = ((nb, df, abs(dy)), [(dy, nb, df, mn)])
for ci in range(1, len(keys)):
    k, kp = keys[ci], keys[ci-1]
    ndp = {}
    for j, dy in enumerate(opts[k]):
        B = col_pads(k, dy)
        bestv = None; bestp = None
        for i, (cost, path) in dp.items():
            dyp = path[-1][0]
            nb, df, mn = pair_eval(col_pads(kp, dyp), B)
            v = (cost[0]+nb, cost[1]+df, cost[2]+abs(dy))
            if bestv is None or v < bestv:
                bestv = v; bestp = path + [(dy, nb, df, mn)]
        if bestv is not None:
            ndp[j] = (bestv, bestp)
    dp = ndp
    print('  after col %5d: %d states, best cost %s' % (k, len(dp), min(v[0] for v in dp.values())))

# tail: last col -> LED
kL = keys[-1]
final = None
for i, (cost, path) in dp.items():
    dy = path[-1][0]
    nb, df, mn = pair_eval(col_pads(kL, dy), LED)
    v = (cost[0]+nb, cost[1]+df, cost[2])
    if final is None or v < final[0]:
        final = (v, path, (nb, df, mn))
if not final:
    print('no solution'); sys.exit(1)
v, path, tail = final
print('\nBEST: bad=%d deficit=%.2f sum|dy|=%.1f' % (v[0], v[1], v[2]))
print('per boundary:')
print('  J20302 -> %5d : dy=%+5.1f bad=%d min_gap=%.3f' % (keys[0], path[0][0], path[0][1], path[0][3]))
for i in range(1, len(path)):
    print('  %5d -> %5d : dy=%+5.1f bad=%d min_gap=%.3f' % (keys[i-1], keys[i], path[i][0], path[i][1], path[i][3]))
print('  %5d -> LED   : dy=%+5.1f bad=%d min_gap=%.3f' % (kL, path[-1][0], tail[0], tail[2]))
plan = dict(target=G, cols={str(keys[i]): dict(dx=0.0, dy=path[i][0]) for i in range(len(path))},
            residual_bad=v[0], residual_deficit=round(v[1], 3))
json.dump(plan, open(OUT, 'w'), indent=1)
print('\nwrote', OUT)
