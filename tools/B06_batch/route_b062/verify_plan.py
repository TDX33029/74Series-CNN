#!/usr/bin/env python3
"""Independent geometric verification of a B06-2 routing plan (shapely).

Checks: H/V/45 angles, track-pad, track-track, via-pad, via-track, via-via
clearance, board-edge margins, and per-net copper connectivity.

Usage: python -I verify_plan.py <board_dump.json> <plan.json> [report.json]
Exit 0 = PASS, 1 = violations, 2 = input error.
"""
import json
import math
import sys
from collections import defaultdict

from shapely.geometry import LineString, Point, box
from shapely.affinity import rotate as sh_rotate, translate as sh_translate
from shapely.ops import unary_union

TRACK_W = 10.0
CLR = 6.0
PAD_MARGIN = CLR + TRACK_W / 2.0
TRACK_CLEAR = 14.02           # centreline distance (10 + 4.02)
VIA_R = 12.0
VIA_PAD_MARGIN = CLR + VIA_R  # 18
VIA_TRACK_CLEAR = VIA_R + TRACK_W / 2.0 + CLR  # 23
VIA_VIA_CLEAR = 24.0 + CLR    # 30
EDGE_TRACK = 15.0
EDGE_VIA = 22.0


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def pad_shape(p):
    sh = p['shape']
    kind = sh[0]
    w = mmnorm(sh[1])
    h = mmnorm(sh[2])
    rot = p.get('rotation') or 0
    if kind == 'RECT' and len(sh) >= 3:
        g = box(-w / 2, -h / 2, w / 2, h / 2)
    elif kind == 'OVAL':
        if w >= h:
            g = LineString([(-(w - h) / 2, 0), ((w - h) / 2, 0)]).buffer(h / 2.0)
        else:
            g = LineString([(0, -(h - w) / 2), (0, (h - w) / 2)]).buffer(w / 2.0)
    else:  # ellipse -> conservative circle (all are circles here)
        g = Point(0, 0).buffer(max(w, h) / 2.0)
    if rot:
        g = sh_rotate(g, rot, origin=(0, 0))
    return sh_translate(g, p['x'], p['y'])


def line_angle_ok(x1, y1, x2, y2, tol=0.02):
    dx, dy = x2 - x1, y2 - y1
    if abs(dx) < tol or abs(dy) < tol:
        return True
    return abs(abs(dx) - abs(dy)) < tol


def main():
    board = json.load(open(sys.argv[1], encoding='utf-8'))
    plan = json.load(open(sys.argv[2], encoding='utf-8'))
    ob = board['outline']['bbox']
    X0, Y0, X1, Y1 = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']
    LAYERS = [1, 2, 15, 16, 17, 18]

    pads = []
    for c in board['components']:
        for p in c.get('pads', []):
            net = (p.get('net') or '').strip()
            pl = p.get('layer')
            if pl == 12 or p.get('hole'):
                layers = list(range(len(LAYERS)))
            elif pl in LAYERS:
                layers = [LAYERS.index(pl)]
            else:
                layers = list(range(len(LAYERS)))
            pads.append({'des': c['designator'], 'pin': p.get('padNumber'), 'net': net,
                         'x': p['x'], 'y': p['y'], 'layers': layers,
                         'shape': pad_shape(p)})

    viol = defaultdict(list)
    plan_nets = {}
    all_lines = []   # (net, layer, LineString)
    all_vias = []    # (net, Point)
    for entry in plan:
        net = entry['net']
        if net not in plan_nets:
            plan_nets[net] = {'lines': [], 'vias': []}
        for ln in entry['lines']:
            l = ln['Layer']
            x1, y1, x2, y2 = ln['X1'], ln['Y1'], ln['X2'], ln['Y2']
            g = LineString([(x1, y1), (x2, y2)])
            plan_nets[net]['lines'].append((l, g, (x1, y1, x2, y2)))
            all_lines.append((net, l, g))
            if not line_angle_ok(x1, y1, x2, y2):
                viol['angle'].append((net, x1, y1, x2, y2))
            for x, y in ((x1, y1), (x2, y2)):
                if not (X0 + EDGE_TRACK <= x <= X1 - EDGE_TRACK and Y0 + EDGE_TRACK <= y <= Y1 - EDGE_TRACK):
                    viol['edge_track'].append((net, x, y))
        for v in entry['vias']:
            x, y = v
            plan_nets[net]['vias'].append(Point(x, y))
            all_vias.append((net, Point(x, y)))
            if not (X0 + EDGE_VIA <= x <= X1 - EDGE_VIA and Y0 + EDGE_VIA <= y <= Y1 - EDGE_VIA):
                viol['edge_via'].append((net, x, y))

    # ---- spatial buckets ----
    B = 100.0
    pad_buckets = [defaultdict(list) for _ in range(len(LAYERS))]
    for p in pads:
        x0, y0, x1, y1 = p['shape'].bounds
        for l in p['layers']:
            for bx in range(int((x0 - 20) // B), int((x1 + 20) // B) + 1):
                for by in range(int((y0 - 20) // B), int((y1 + 20) // B) + 1):
                    pad_buckets[l][(bx, by)].append(p)
    line_buckets = [defaultdict(list) for _ in range(len(LAYERS))]
    for net, l, g in all_lines:
        x0, y0, x1, y1 = g.bounds
        for bx in range(int((x0 - 17) // B), int((x1 + 17) // B) + 1):
            for by in range(int((y0 - 17) // B), int((y1 + 17) // B) + 1):
                line_buckets[l][(bx, by)].append((net, g))
    via_buckets = defaultdict(list)
    for net, pt in all_vias:
        x, y = pt.x, pt.y
        for bx in range(int((x - 31) // B), int((x + 31) // B) + 1):
            for by in range(int((y - 31) // B), int((y + 31) // B) + 1):
                via_buckets[(bx, by)].append((net, pt))

    # ---- pad clearance for tracks and vias ----
    for net, l, g in all_lines:
        x0, y0, x1, y1 = g.bounds
        seen = set()
        for bx in range(int((x0 - 20) // B), int((x1 + 20) // B) + 1):
            for by in range(int((y0 - 20) // B), int((y1 + 20) // B) + 1):
                for p in pad_buckets[l].get((bx, by), ()):
                    if id(p) in seen:
                        continue
                    seen.add(id(p))
                    if p['net'] == net:
                        continue
                    d = g.distance(p['shape'])
                    if d < PAD_MARGIN - 0.01:
                        viol['track_pad'].append((net, l, p['des'], p['pin'], round(d, 2)))
    for net, pt in all_vias:
        x, y = pt.x, pt.y
        for l in range(len(LAYERS)):
            seen = set()
            for bx in range(int((x - 30) // B), int((x + 30) // B) + 1):
                for by in range(int((y - 30) // B), int((y + 30) // B) + 1):
                    for p in pad_buckets[l].get((bx, by), ()):
                        if id(p) in seen:
                            continue
                        seen.add(id(p))
                        if p['net'] == net:
                            continue
                        d = pt.distance(p['shape'])
                        if d < VIA_PAD_MARGIN - 0.01:
                            viol['via_pad'].append((net, p['des'], p['pin'], round(d, 2)))

    # ---- track-track ----
    checked = set()
    for l, buckets in enumerate(line_buckets):
        for key, items in buckets.items():
            n = len(items)
            for i in range(n):
                ni, gi = items[i]
                for j in range(i + 1, n):
                    nj, gj = items[j]
                    if ni == nj:
                        continue
                    ck = (id(gi), id(gj))
                    if ck in checked:
                        continue
                    checked.add(ck)
                    d = gi.distance(gj)
                    if d < TRACK_CLEAR - 0.01:
                        viol['track_track'].append((ni, nj, l, round(d, 2)))

    # ---- track-via / via-via ----
    for net, l, g in all_lines:
        x0, y0, x1, y1 = g.bounds
        seen = set()
        for bx in range(int((x0 - 31) // B), int((x1 + 31) // B) + 1):
            for by in range(int((y0 - 31) // B), int((y1 + 31) // B) + 1):
                for vnet, pt in via_buckets.get((bx, by), ()):
                    if vnet == net or id(pt) in seen:
                        continue
                    seen.add(id(pt))
                    d = g.distance(pt)
                    if d < VIA_TRACK_CLEAR - 0.01:
                        viol['track_via'].append((net, vnet, l, round(d, 2)))
    for i in range(len(all_vias)):
        ni, pi = all_vias[i]
        x, y = pi.x, pi.y
        for bx in range(int((x - 31) // B), int((x + 31) // B) + 1):
            for by in range(int((y - 31) // B), int((y + 31) // B) + 1):
                for nj, pj in via_buckets.get((bx, by), ()):
                    if ni == nj or id(pj) <= id(pi):
                        continue
                    d = pi.distance(pj)
                    if d < VIA_VIA_CLEAR - 0.01:
                        viol['via_via'].append((ni, nj, round(d, 2)))

    # ---- connectivity per net ----
    conn_fail = []
    for net, d in plan_nets.items():
        objs = []
        # [type, layer, geom]
        for l, g, raw in d['lines']:
            objs.append(('line', l, g))
        for pt in d['vias']:
            objs.append(('via', -1, pt.buffer(VIA_R)))
        net_pads = [p for p in pads if p['net'] == net]
        for p in net_pads:
            objs.append(('pad', p['layers'], p['shape']))
        if len(net_pads) < 2:
            continue
        n = len(objs)
        par = list(range(n))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                par[rb] = ra

        for i in range(n):
            ti, li, gi = objs[i]
            for j in range(i + 1, n):
                tj, lj, gj = objs[j]
                touch = False
                if ti == 'line' and tj == 'line':
                    if li == lj and gi.distance(gj) <= TRACK_W + 0.5:
                        touch = True
                elif ti == 'line' and tj == 'pad':
                    if li in lj and gi.distance(gj) <= 0.5:
                        touch = True
                elif ti == 'pad' and tj == 'line':
                    if lj in li and gi.distance(gj) <= 0.5:
                        touch = True
                elif ti == 'line' and tj == 'via':
                    if gi.distance(gj) <= VIA_R + 0.5:
                        touch = True
                elif ti == 'via' and tj == 'line':
                    if gj.distance(gi) <= VIA_R + 0.5:
                        touch = True
                elif ti == 'via' and tj == 'via':
                    if gi.distance(gj) <= 0.5:
                        touch = True
                elif ti == 'via' and tj == 'pad':
                    if gi.distance(gj) <= 0.5:
                        touch = True
                elif ti == 'pad' and tj == 'via':
                    if gi.distance(gj) <= 0.5:
                        touch = True
                if touch:
                    union(i, j)
        pad_ids = [i for i, o in enumerate(objs) if o[0] == 'pad']
        roots = {find(i) for i in pad_ids}
        if len(roots) > 1:
            conn_fail.append((net, len(net_pads), len(roots)))

    total = {k: len(v) for k, v in viol.items()}
    print('plan nets:', len(plan_nets))
    print('tracks:', len(all_lines), 'vias:', len(all_vias))
    print('violations:', json.dumps(total))
    for k in ('angle', 'edge_track', 'edge_via', 'track_pad', 'via_pad', 'track_track', 'track_via', 'via_via'):
        for x in viol.get(k, [])[:8]:
            print(' ', k, x)
    print('connectivity failures:', len(conn_fail))
    for x in conn_fail[:20]:
        print(' ', x)
    ok = not viol and not conn_fail
    print('RESULT', 'PASS' if ok else 'FAIL')
    if len(sys.argv) > 3:
        json.dump({'violations': {k: v for k, v in viol.items()}, 'conn_fail': conn_fail,
                   'tracks': len(all_lines), 'vias': len(all_vias),
                   'result': 'PASS' if ok else 'FAIL'},
                  open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
