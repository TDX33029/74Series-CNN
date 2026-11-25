#!/usr/bin/env python3
"""Solve the B04-2 TH-pad clearance problem.

Given: board X span (J20302 fixed on left at x=95, LED column fixed on right at
x=3847) is saturated: sum(column pad widths)=3570.6 mil vs available 3592.94,
so 9 boundaries share only 22.34 mil -> 2.48 avg. DRC needs 5.984 each => deficit
31.5 mil. Pure X translation is therefore mathematically infeasible.

Fix: interleave adjacent DIP columns in Y (half-pitch stagger). A relative Y
offset of dy reduces the X center distance needed for the same measured gap:
needed_dx(G, dy) = sqrt((r1+r2+G)^2 - dy^2)
With alternating column offsets only +/-dy/2 per column, so each column moves a
small amount, well inside its pad-Y headroom.

This script searches stagger amplitude A and target gap G, greedily propagating
minimal X spacing from J20302 to the LED column, and reports feasibility.
"""
import json, sys, math, itertools
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import gap_mil, mil

DUMP = sys.argv[1] if len(sys.argv) > 1 else 'tools/routing_batch/applied/B04-2_CONV1/retry2/_baseline_zero.json'
dump = json.load(open(DUMP, encoding='utf-8'))
BX0, BX1, BY0, BY1 = 0.0, 3937.01, -3228.35, 0.0
EDGE = 12.0

comps = dump['components']
by = {c['designator']: c for c in comps}

# ---- columns of chips (anchor x grouped) ----
groups = {}
for c in comps:
    if c['designator'].startswith('U'):
        groups.setdefault(round(c['x'] / 5.0) * 5, []).append(c)
colkeys = sorted(groups)

def shift_pads(c, dx, dy):
    out = []
    for p in c['pads']:
        q = dict(p); q['x'] = p['x'] + dx; q['y'] = p['y'] + dy
        out.append(q)
    return out

def col_pads(k, dx=0.0, dy=0.0):
    return [p for c in groups[k] for p in shift_pads(c, dx, dy)]

J = [c for c in comps if c['designator'].startswith('J')]
LED = [c for c in comps if c['designator'].startswith('LED')]
J_pads = [p for c in J for p in c['pads']]
LED_pads = [p for c in LED for p in c['pads']]

def min_gap(pa, pb):
    best = 1e9
    for a in pa:
        ar = max(mil(a['width']), mil(a['height'])) / 2 + 2
        for b in pb:
            br = max(mil(b['width']), mil(b['height'])) / 2 + 2
            if abs(a['x'] - b['x']) > ar + br + 20: continue
            if abs(a['y'] - b['y']) > ar + br + 20: continue
            if (a.get('net') or '') and a.get('net') == b.get('net'): continue
            g = gap_mil(a, b)
            if g < best: best = g
            if best < -100: return best
    return best

def required_dx(pa, pb, G, dy_guess=None, lo=-150.0, hi=400.0):
    """minimal relative dx (pb shifted right of pa) achieving min gap >= G"""
    def ok(dx):
        return min_gap(pa, [dict(p, x=p['x'] + dx) for p in pb]) >= G
    # ensure upper bound works
    while not ok(hi) and hi < 1200: hi *= 2
    if not ok(hi): return None
    for _ in range(40):
        mid = (lo + hi) / 2
        if ok(mid): hi = mid
        else: lo = mid
    return hi

# Y headroom check per column (pads only)
def y_budget(k):
    top = max(p['y'] + mil(p['height'])/2 for p in groups[k][0]['pads'] )  # placeholder
    top = max(p['y'] + mil(p['height'])/2 for c in groups[k] for p in c['pads'])
    bot = min(p['y'] - mil(p['height'])/2 for c in groups[k] for p in c['pads'])
    up = (BY1 - EDGE) - top
    dn = (BY0 + EDGE) - bot      # negative number = how far down we can go
    return up, dn

print('== column Y budgets (pads, %.0f mil edge) ==' % EDGE)
for k in colkeys:
    up, dn = y_budget(k)
    print('  col %5d  up<=%+7.2f  down>=%+7.2f' % (k, up, dn))

def evaluate(A, G):
    """A = stagger amplitude (peak-to-peak = A); offsets alternate +A/2,-A/2"""
    dys = [(+A/2 if i % 2 == 0 else -A/2) for i in range(len(colkeys))]
    # clamp each to its budget
    for i, k in enumerate(colkeys):
        up, dn = y_budget(k)
        dys[i] = min(max(dys[i], dn), up)
    xs = []
    # J -> col0
    p0 = col_pads(colkeys[0], 0, dys[0])
    dx = required_dx(J_pads, p0, G, lo=-80, hi=300)
    if dx is None: return None
    xs.append(dx)
    for i in range(1, len(colkeys)):
        pa = col_pads(colkeys[i-1], xs[i-1], dys[i-1])
        pb = col_pads(colkeys[i], 0, dys[i])
        step = required_dx(pa, pb, G, lo=-200, hi=300)
        if step is None: return None
        xs.append(xs[i-1] + step)
    # last -> LED
    plast = col_pads(colkeys[-1], xs[-1], dys[-1])
    led_room = min(p['x'] - mil(p['width'])/2 for p in LED_pads) - 5.984
    last_right = max(p['x'] + mil(p['width'])/2 for p in plast)
    slack = led_room - last_right
    # board edges
    left_ok = min(p['x'] - mil(p['width'])/2 for p in col_pads(colkeys[0], xs[0], dys[0]))
    return dict(dys=dys, xs=xs, slack=slack, last_right=last_right, led_room=led_room,
                left_edge=left_ok, G=G, A=A)

print('\n== feasibility sweep (target gap G, stagger A) ==')
best = None
for A in (0, 20, 30, 40, 45, 50, 60, 70):
    for G in (6.2, 7.0, 8.0, 10.0, 12.0, 15.0, 20.0):
        r = evaluate(A, G)
        if r is None:
            print('  A=%3d G=%5.1f  INFEASIBLE (no dx solution)' % (A, G)); continue
        flag = 'FITS' if r['slack'] >= 0 else 'over by %.1f' % (-r['slack'])
        print('  A=%3d G=%5.1f  slack=%+8.2f  %s   dys=%s' % (
            A, G, r['slack'], flag, ','.join('%+.1f' % v for v in r['dys'])))
        if r['slack'] >= 0:
            score = (G, -A)
            if best is None or score > best[0]:
                best = (score, r)
if best:
    print('\nBEST: G=%.1f A=%d slack=%.2f' % (best[1]['G'], best[1]['A'], best[1]['slack']))
    print(json.dumps({str(k): v for k, v in best[1].items()}, indent=1))
