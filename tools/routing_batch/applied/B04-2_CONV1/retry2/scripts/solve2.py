#!/usr/bin/env python3
"""Chain-DP layout solver for B04-2 TH-pad clearance.

Model: 8 DIP chip columns, order fixed in X. Between adjacent columns the pads
are at the same 100 mil pitch, so a relative Y offset of ~50 mil separates the
nearest pad pair and relaxes the X requirement (pads are rounded: stadium/circle).
J20302 (left) and the LED column (right) are FIXED.

For each boundary we binary-search the minimal X push that yields target gap G,
as a function of the two columns' Y offsets; then a DP over the 8-column chain
minimises the total X push. Feasible iff total <= available X slack.
"""
import json, sys, math, itertools
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

DUMP = sys.argv[1]
TARGET = float(sys.argv[2]) if len(sys.argv) > 2 else 6.5
dump = json.load(open(DUMP, encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 10.0

# ---------- pad bookkeeping ----------
def padrec(p, des, net):
    g = geom(p)
    if g[0] == 'rect':
        rr = max(g[3], g[4]) / 2
    else:
        rr = max(g[3], g[4]) / 2 + g[5]
    return dict(g=g, des=des, net=net or '', num=p['padNumber'], r=rr)

comps = dump['components']
cols = {}
for c in comps:
    if c['designator'].startswith('U'):
        cols.setdefault(round(c['x'] / 5.0) * 5, []).append(c)
colkeys = sorted(cols)
coldata = []
for k in colkeys:
    pads = []
    for c in cols[k]:
        for p in c.get('pads') or []:
            pads.append(padrec(p, c['designator'], p.get('net')))
    # pad Y budgets (pads only) + body
    top = max(p['g'][2] + (p['g'][4]/2 if p['g'][0]=='rect' else p['g'][4]/2+p['g'][5]) for p in pads)
    bot = min(p['g'][2] - (p['g'][4]/2 if p['g'][0]=='rect' else p['g'][4]/2+p['g'][5]) for p in pads)
    btop = max(c['bbox']['maxY'] for c in cols[k]); bbot = min(c['bbox']['minY'] for c in cols[k])
    up = min(BY1-EDGE-top, BY1-btop)
    dn = max(BY0+EDGE-bot, BY0-bbot)   # negative
    xlo = min(a['g'][1] - (a['g'][3]/2 if a['g'][0] == 'rect' else a['g'][3]/2 + a['g'][5]) for a in pads)
    xhi = max(a['g'][1] + (a['g'][3]/2 if a['g'][0] == 'rect' else a['g'][3]/2 + a['g'][5]) for a in pads)
    coldata.append(dict(key=k, pads=pads, up=up, dn=dn, w=xhi-xlo))

J = [p for c in comps if c['designator'].startswith('J') for p in (c.get('pads') or [])]
LED = [p for c in comps if c['designator'].startswith('LED') for p in (c.get('pads') or [])]
Jp = [padrec(p, 'J20302', p.get('net')) for p in J]
LEDp = [padrec(p, 'LED', p.get('net')) for p in LED]

def mingap(A, B, dya=0.0, dyb=0.0, dxb=0.0):
    """min pad gap between sets A and B (B translated by dxb,d yb; A by dya)"""
    best = 1e9
    Bl = [(b['g'], b['net'], b['r']) for b in B]
    for a in A:
        ga = a['g']; na = a['net']; ra = a['r']
        ax = ga[1]; ay = ga[2] + dya
        for gb, nb, rb in Bl:
            if na and na == nb: continue
            bx = gb[1] + dxb; by = gb[2] + dyb
            if abs(bx-ax) > ra+rb+40: continue
            if abs(by-ay) > ra+rb+40: continue
            p1 = dict(width=0, height=0, x=ax, y=ay, shape=['RECT'])
            # rebuild minimal pseudo pads for gap_mil
            def mk(g, dx, dy):
                if g[0] == 'rect':
                    return {'width': g[3], 'height': g[4], 'x': g[1]+dx, 'y': g[2]+dy, 'shape': ['RECT']}
                return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1]+dx, 'y': g[2]+dy, 'shape': ['OVAL']}
            g = gap_mil(mk(ga, 0, dya), mk(gb, dxb, dyb))
            if g < best: best = g
            if best < -500: return best
    return best

def required_push(A, B, dya, dyb, G, hi=200.0):
    """minimal dxb>=0 so that min gap(A,B) >= G"""
    if mingap(A, B, dya, dyb, 0.0) >= G: return 0.0
    lo = 0.0
    if mingap(A, B, dya, dyb, hi) < G: return None
    for _ in range(30):
        mid = (lo+hi)/2
        if mingap(A, B, dya, dyb, mid) >= G: hi = mid
        else: lo = mid
    return hi

def cands(cd):
    up = cd['up']; dn = cd['dn']
    base = [0.0, -50.0, -60.0, -84.0, -100.0, -120.0, -35.0, -70.0, 50.0, 60.0, 84.0, 35.0, 25.0, -25.0]
    out = sorted({v for v in base if dn <= v <= up} | {0.0})
    return out

print('columns:')
for cd in coldata:
    print('  col %5d pads=%3d width=%6.1f  dy range [%+7.1f, %+6.1f] candidates=%s' % (
        cd['key'], len(cd['pads']), cd['w'], cd['dn'], cd['up'],
        ','.join('%+.0f' % v for v in cands(cd))))

# ---------- DP over chain ----------
# state = chosen dy index of column k; cost = cumulative X push
INF = 1e18
best = {}
# boundary 0: J -> col0
c0 = coldata[0]
dp = {}
for i, d in enumerate(cands(c0)):
    push = required_push(Jp, c0['pads'], 0.0, d, TARGET)
    dp[i] = (push if push is not None else INF, [(d, push)])
for k in range(1, len(coldata)):
    cd = coldata[k]; prev = coldata[k-1]
    ndp = {}
    for j, d in enumerate(cands(cd)):
        bestv = INF; bestpath = None
        for i, (cost, path) in dp.items():
            if cost >= INF: continue
            dprev = path[-1][0]
            push = required_push(prev['pads'], cd['pads'], dprev, d, TARGET)
            if push is None: continue
            v = cost + push
            if v < bestv: bestv = v; bestpath = path + [(d, push)]
        if bestpath: ndp[j] = (bestv, bestpath)
    dp = ndp
    if not dp:
        print('NO DP solution at column %d' % cd['key']); break

# final boundary col7 -> LED
last = coldata[-1]
final = None
for i, (cost, path) in dp.items():
    dlast = path[-1][0]
    push = required_push(last['pads'], LEDp, dlast, 0.0, TARGET)
    if push is None: continue
    total = cost + push
    if final is None or total < final[0]:
        final = (total, path, push)
if not final:
    print('INFEASIBLE: no chain solution'); sys.exit(1)

avail = 22.34   # computed: (LED_left - J_right) - sum(column widths)
tot, path, ledpush = final
print('\nTARGET G=%.2f mil : minimal total X push = %.2f mil (available %.2f) -> %s' % (
    TARGET, tot, avail, 'FITS' if tot <= avail else 'OVER by %.2f' % (tot-avail)))
print('plan:')
print('  J20302 -> col %5d dy=%+6.1f push=%6.2f' % (coldata[0]['key'], path[0][0], path[0][1]))
for k in range(1, len(path)):
    print('  col %5d -> col %5d dy=%+6.1f push=%6.2f' % (coldata[k-1]['key'], coldata[k]['key'], path[k][0], path[k][1]))
print('  col %5d -> LED   dy=%+6.1f push=%6.2f' % (coldata[-1]['key'], 0.0, ledpush))
print('  total push %.2f' % tot)
json.dump(dict(target=TARGET, total=tot, avail=avail,
               plan=[dict(key=coldata[i]['key'], dy=path[i][0], push=path[i][1]) for i in range(len(path))],
               led_push=ledpush), open(sys.argv[3] if len(sys.argv) > 3 else 'plan_dp.json', 'w'), indent=1)
