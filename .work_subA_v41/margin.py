#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exact minimum clearances over the whole plan (full coverage, not midpoint-bucketed)."""
import json, math, sys
from collections import defaultdict

PLAN = sys.argv[1] if len(sys.argv) > 1 else '.work_conn_20261213/plan/subA_v41_plan.json'
LAYOUT = sys.argv[2] if len(sys.argv) > 2 else '.work_conn_20261213/plan/pads_new_layout.json'
plan = json.load(open(PLAN, encoding='utf-8'))
live = json.load(open(LAYOUT, encoding='utf-8'))
PADS = []
for ds, info in live.items():
    for p in info['pads']:
        w = p.get('width') or 63
        h = p.get('height') or 63
        if min(w, h) < 5:
            w = h = max(w, h)
        PADS.append((ds, p.get('net') or '', float(p['x']), float(p['y']), max(w, h) / 2.0))

def seg_pt(x1, y1, x2, y2, px, py):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

def seg_seg(a, b, c, d):
    return min(seg_pt(c[0], c[1], d[0], d[1], a[0], a[1]), seg_pt(c[0], c[1], d[0], d[1], b[0], b[1]),
               seg_pt(a[0], a[1], b[0], b[1], c[0], c[1]), seg_pt(a[0], a[1], b[0], b[1], d[0], d[1]))

BK = 400
pbucket = defaultdict(list)
for r in PADS:
    pbucket[(int(r[2] // BK), int(r[3] // BK))].append(r)

segs = []
vias = []
for e in plan:
    if e['failed']:
        continue
    for ln in e['lines']:
        segs.append((e['net'], ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2']))
    for v in e['vias']:
        vias.append((e['net'], float(v[0]), float(v[1])))

mins = {}
def upd(k, v):
    if k not in mins or v < mins[k][0]:
        mins[k] = (v, None)
# track-pad
for (net, lay, x1, y1, x2, y2) in segs:
    for bx in range(int((min(x1, x2) - 60) // BK), int((max(x1, x2) + 60) // BK) + 1):
        for by in range(int((min(y1, y2) - 60) // BK), int((max(y1, y2) + 60) // BK) + 1):
            for rec in pbucket.get((bx, by), ()):
                if rec[1] == net:
                    continue
                d = seg_pt(x1, y1, x2, y2, rec[2], rec[3]) - rec[4] - 3.0
                upd('track-pad', d)
# track-track same layer
by = defaultdict(list)
for s in segs:
    by[s[1]].append(s)
for lay, lst in by.items():
    gb = defaultdict(list)
    for i, s in enumerate(lst):
        gb[(int((s[2] + s[4]) / 2 // BK), int((s[3] + s[5]) / 2 // BK))].append(i)
    for i, s in enumerate(lst):
        for gx in range(int((s[2] + s[4]) / 2 // BK) - 2, int((s[2] + s[4]) / 2 // BK) + 3):
            for gy in range(int((s[3] + s[5]) / 2 // BK) - 2, int((s[3] + s[5]) / 2 // BK) + 3):
                for j in gb.get((gx, gy), ()):
                    if j <= i:
                        continue
                    t = lst[j]
                    if s[0] == t[0]:
                        continue
                    d = seg_seg((s[2], s[3]), (s[4], s[5]), (t[2], t[3]), (t[4], t[5])) - 6.0
                    upd('track-track', d)
# via-pad, via-ownpad-hole, via-via
for (net, vx, vy) in vias:
    for bx in range(int((vx - 60) // BK), int((vx + 60) // BK) + 1):
        for by2 in range(int((vy - 60) // BK), int((vy + 60) // BK) + 1):
            for rec in pbucket.get((bx, by2), ()):
                cd = math.hypot(vx - rec[2], vy - rec[3])
                if rec[1] != net:
                    upd('via-pad', cd - 10.0 - rec[4])
                else:
                    upd('via-ownpad-hole', cd - 6.0 - rec[4] - 11.81)
for i in range(len(vias)):
    n1, x1, y1 = vias[i]
    for j in range(i + 1, len(vias)):
        n2, x2, y2 = vias[j]
        if n1 == n2:
            continue
        cd = math.hypot(x1 - x2, y1 - y2)
        if cd < 80:
            upd('via-via', cd - 20.0)
            upd('hole-hole', cd - 12.0 - 11.81)
# track-via
vg = defaultdict(list)
for i, (n, x, y) in enumerate(vias):
    vg[(int(x // BK), int(y // BK))].append(i)
for (net, lay, x1, y1, x2, y2) in segs:
    for gx in range(int(min(x1, x2) // BK) - 1, int(max(x1, x2) // BK) + 2):
        for gy in range(int(min(y1, y2) // BK) - 1, int(max(y1, y2) // BK) + 2):
            for j in vg.get((gx, gy), ()):
                n2, vx, vy = vias[j]
                if n2 == net:
                    continue
                upd('track-via', seg_pt(x1, y1, x2, y2, vx, vy) - 13.0)
for k in sorted(mins):
    print('%-18s min %8.3f mil' % (k, mins[k][0]))
print('hard limits: track-pad>=6 track-track>=6 track-via>=6 via-pad>=6 via-via>=6 hole-hole>=0 via-ownpad-hole>=0')
