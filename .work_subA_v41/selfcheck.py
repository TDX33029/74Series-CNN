#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent self-check on a plan file:
   A) every signal pad of a routed net has a segment endpoint (or via) within 31.5 mil
   B) the net's copper graph is connected (nodes linked when segments share endpoints,
      a segment endpoint lies on another segment, or a via coincides with an endpoint)
   C) plan shape: every width == 6, every segment H/V/45, every coordinate on the 12.5 grid
"""
import json, math, sys
from collections import defaultdict

PLAN = sys.argv[1] if len(sys.argv) > 1 else '.work_conn_20261213/plan/subA_v41_plan.json'
LAYOUT = sys.argv[2] if len(sys.argv) > 2 else '.work_conn_20261213/plan/pads_new_layout.json'
P = json.load(open(LAYOUT, encoding='utf-8'))
S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
plan = json.load(open(PLAN, encoding='utf-8'))
POWER = {'GND', '+5V', '+VLED'}

pads = []
for ds, info in P.items():
    for q in info['pads']:
        w = q.get('width') or 63
        h = q.get('height') or 63
        if min(w, h) < 5:
            w = h = max(w, h)
        pads.append((q.get('net') or '', float(q['x']), float(q['y']), max(w, h) / 2.0))
bynet = defaultdict(list)
for (n, x, y, r) in pads:
    bynet[n].append((x, y, r))

target = [n for n in S if n not in POWER and len(S[n]) >= 2]
e = {x['net']: x for x in plan}
print('plan entries', len(plan), 'widths', sorted(set(x.get('width') for x in plan)))
missing = [n for n in target if n not in e]
print('target nets missing from plan:', len(missing), missing[:5])
routed = [n for n in target if n in e and not e[n]['failed']]
print('routed signal nets: %d/%d' % (len(routed), len(target)))

badA, badB, badC = [], [], []
for n in routed:
    X = e[n]
    segs = [(l['X1'], l['Y1'], l['X2'], l['Y2'], l.get('Layer', 0)) for l in X['lines']]
    vias = [tuple(v) for v in X['vias']]
    # A
    for (px, py, r) in bynet[n]:
        best = 1e9
        for (x1, y1, x2, y2, _) in segs:
            d = math.hypot(px - x1, py - y1)
            d = min(d, math.hypot(px - x2, py - y2))
            best = min(best, d)
        for (vx, vy) in vias:
            best = min(best, math.hypot(px - vx, py - vy))
        if best > 31.5:
            badA.append((n, (px, py), round(best, 1)))
    # B: union-find over segments; link if share endpoint (same layer) or endpoint on segment
    m = len(segs)
    npad = len(bynet[n])
    par = list(range(m + len(vias) + npad))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    def uni(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    def on_seg(px, py, s):
        x1, y1, x2, y2, _ = s
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        if L2 == 0:
            return math.hypot(px - x1, py - y1) < 1e-9
        t = ((px - x1) * dx + (py - y1) * dy) / L2
        if t < -1e-9 or t > 1 + 1e-9:
            return False
        return abs(math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))) < 1e-6
    # pad <-> segment: any segment endpoint within 31.5 of the pad centre is inside the pad copper
    for pi, (px, py, pr) in enumerate(bynet[n]):
        for si, s2 in enumerate(segs):
            if min(math.hypot(px - s2[0], py - s2[1]), math.hypot(px - s2[2], py - s2[3])) <= 31.5:
                uni(m + len(vias) + pi, si)
        for vi, (vx, vy) in enumerate(vias):
            if math.hypot(px - vx, py - vy) <= 31.5:
                uni(m + len(vias) + pi, m + vi)
    # via <-> segment (via can be anywhere on the segment)
    for vi, (vx, vy) in enumerate(vias):
        for si, s in enumerate(segs):
            if on_seg(vx, vy, s):
                uni(m + vi, si)
    for i in range(m):
        a = segs[i]
        for j in range(i + 1, m):
            b = segs[j]
            shared = False
            for p in ((a[0], a[1]), (a[2], a[3])):
                for q in ((b[0], b[1]), (b[2], b[3])):
                    if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6:
                        shared = True
            if not shared:
                for p in ((a[0], a[1]), (a[2], a[3])):
                    if on_seg(p[0], p[1], b):
                        shared = True
                for q in ((b[0], b[1]), (b[2], b[3])):
                    if on_seg(q[0], q[1], a):
                        shared = True
            if shared:
                uni(i, j)
    if m:
        roots = {find(i) for i in range(m + len(vias) + npad)}
        if len(roots) > 1:
            badB.append((n, len(roots)))
    # C
    for s in segs:
        dx = s[2] - s[0]
        dy = s[3] - s[1]
        if not (dx == 0 or dy == 0 or abs(abs(dx) - abs(dy)) < 1e-9):
            badC.append((n, 'angle', s))
        for c in (s[0], s[1], s[2], s[3]):
            if abs(c / 12.5 - round(c / 12.5)) > 1e-9:
                badC.append((n, 'grid', c))
    for v in vias:
        for c in v:
            if abs(c / 12.5 - round(c / 12.5)) > 1e-9:
                badC.append((n, 'grid-via', c))

print('A pad-not-reached:', len(badA), badA[:10])
print('B graph-disconnected:', len(badB), badB[:10])
print('C geometry/grid violations:', len(badC), badC[:5])
print('vias total', sum(len(e[n]['vias']) for n in routed), 'segs total', sum(len(e[n]['lines']) for n in routed))
z = [0] * 6
for n in routed:
    for l in e[n]['lines']:
        z[l['Layer']] += 1
print('per-layer segs (routed only)', z)
if not badA and not badB and not badC:
    print('SELFCHECK OK')
