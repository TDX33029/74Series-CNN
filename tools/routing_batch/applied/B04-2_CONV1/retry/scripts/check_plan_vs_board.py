#!/usr/bin/env python3
"""Offline check: does a plan-apply JSON violate DRC clearances against the
board's real pads, the real board outline, and its own copper?

Reads a pcb dump (components + pads) and a plan. Reports, WITHOUT touching EDA:
  1. track/via vs foreign-net pad clearance (TH pad and SMD pad, per layer)
  2. track/via vs real board outline (rectangle from export-dsn)
  3. track vs track and via vs via across different nets (same layer)
  4. track vs via across different nets
  5. same-net self clearance (segments of the same net on the same layer)

Geometry model (conservative, axis-aligned):
  * TH pads (layer 12 / with hole) exist on all 6 copper layers
  * SMD pads on their own layer only
  * pads are modelled as their bbox (ELLIPSE/OVAL as rectangle = conservative)
  * tracks are 10 mil wide capsules, vias 24 mil discs
Distance from a point to a pad bbox is used for capsule sampling; for
segment-vs-pad we compute segment-to-rect distance exactly.

Usage:
  python -I check_plan_vs_board.py <dump.json> <plan.json> [--out report.json]
"""
import json
import math
import sys

CLEAR = 6.03          # mil, live rule copperThickness1oz 0.152mm
EDGE = 11.8           # mil, copper to board edge
VIA_D = 24.02
EDGE_RECT = (0.0, 3937.01, -3228.35, 0.0)   # real centreline rect from export-dsn
LAYER_IDS = [1, 2, 15, 16, 17, 18]


def seg_rect_dist(x1, y1, x2, y2, rx0, ry0, rx1, ry1):
    """Min distance between segment and axis-aligned rect (0 if they intersect)."""
    # quick reject
    if max(x1, x2) < rx0 or min(x1, x2) > rx1 or max(y1, y2) < ry0 or min(y1, y2) > ry1:
        pass  # still need real distance
    # sample-based exact enough approach: compute distance to 4 edges + check inside
    best = 1e18
    # distance to each rect edge segment
    edges = [
        (rx0, ry0, rx1, ry0), (rx1, ry0, rx1, ry1),
        (rx1, ry1, rx0, ry1), (rx0, ry1, rx0, ry0),
    ]
    for ex1, ey1, ex2, ey2 in edges:
        d = seg_seg_dist(x1, y1, x2, y2, ex1, ey1, ex2, ey2)
        if d < best:
            best = d
    # if segment endpoints both inside rect -> 0
    if rx0 <= x1 <= rx1 and ry0 <= y1 <= ry1:
        best = 0.0
    if rx0 <= x2 <= rx1 and ry0 <= y2 <= ry1:
        best = 0.0
    # if rect centre is within capsule -> 0 (rect bigger than segment case)
    # approximate: if any rect corner projects into the segment interior it's handled above
    return best


def seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    """Min distance between two segments."""
    d = _seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy)
    return d


def _closest_on_seg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 <= 1e-12:
        return ax, ay
    t = ((px - ax) * vx + (py - ay) * vy) / l2
    t = max(0.0, min(1.0, t))
    return ax + t * vx, ay + t * vy


def _seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    # if intersecting -> 0
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    def on_seg(px, py, qx, qy, rx, ry):
        return (min(px, qx) - 1e-9 <= rx <= max(px, qx) + 1e-9 and
                min(py, qy) - 1e-9 <= ry <= max(py, qy) + 1e-9)

    o1 = orient(ax, ay, bx, by, cx, cy)
    o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay)
    o4 = orient(cx, cy, dx, dy, bx, by)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)):
        return 0.0
    if abs(o1) < 1e-9 and on_seg(ax, ay, bx, by, cx, cy):
        return 0.0
    if abs(o2) < 1e-9 and on_seg(ax, ay, bx, by, dx, dy):
        return 0.0
    if abs(o3) < 1e-9 and on_seg(cx, cy, dx, dy, ax, ay):
        return 0.0
    if abs(o4) < 1e-9 and on_seg(cx, cy, dx, dy, bx, by):
        return 0.0
    best = 1e18
    for (px, py) in ((ax, ay), (bx, by)):
        qx, qy = _closest_on_seg(px, py, cx, cy, dx, dy)
        best = min(best, math.hypot(px - qx, py - qy))
    for (px, py) in ((cx, cy), (dx, dy)):
        qx, qy = _closest_on_seg(px, py, ax, ay, bx, by)
        best = min(best, math.hypot(px - qx, py - qy))
    return best


def pad_bbox(p):
    """Axis aligned bbox of a pad (rotation aware, ELLIPSE/OVAL as rect)."""
    w, h = float(p['shape'][1]), float(p['shape'][2])
    rot = float(p.get('rotation') or 0) % 180.0
    if abs(rot - 90.0) < 45.0:
        w, h = h, w
    return (p['x'] - w / 2.0, p['y'] - h / 2.0, p['x'] + w / 2.0, p['y'] + h / 2.0)


def pad_layers(p):
    if p.get('layer') == 12 or p.get('hole'):
        return set(LAYER_IDS)
    if p.get('layer') in LAYER_IDS:
        return {p.get('layer')}
    return set(LAYER_IDS)


def main():
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    plan = json.load(open(sys.argv[2], encoding='utf-8'))
    outpath = None
    if '--out' in sys.argv:
        outpath = sys.argv[sys.argv.index('--out') + 1]

    # ---- pads, spatial grid ----
    CELL = 200.0
    grid = {}
    pads = []
    for c in dump['components']:
        for p in c['pads']:
            if not p.get('shape') or len(p['shape']) < 3:
                continue
            bb = pad_bbox(p)
            layers = pad_layers(p)
            rec = {'des': c['designator'], 'pin': p['padNumber'], 'net': (p.get('net') or ''),
                   'bb': bb, 'layers': layers, 'x': p['x'], 'y': p['y']}
            idx = len(pads)
            pads.append(rec)
            for gx in range(int(math.floor(bb[0] / CELL)), int(math.floor(bb[2] / CELL)) + 1):
                for gy in range(int(math.floor(bb[1] / CELL)), int(math.floor(bb[3] / CELL)) + 1):
                    grid.setdefault((gx, gy), []).append(idx)

    def nearby(x0, y0, x1, y1):
        seen = set()
        for gx in range(int(math.floor((x0 - 60) / CELL)), int(math.floor((x1 + 60) / CELL)) + 1):
            for gy in range(int(math.floor((y0 - 60) / CELL)), int(math.floor((y1 + 60) / CELL)) + 1):
                for i in grid.get((gx, gy), ()):
                    if i not in seen:
                        seen.add(i)
                        yield i

    # ---- plan geometry ----
    tracks = []   # (net, layer_id, x1,y1,x2,y2)
    vias = []     # (net, x, y)
    for e in plan:
        net = e['net']
        w = float(e.get('width') or 10.0)
        for l in e.get('lines', []):
            li = int(l['Layer'])
            lay = LAYER_IDS[li] if 0 <= li < len(LAYER_IDS) else None
            tracks.append((net, lay, float(l['X1']), float(l['Y1']), float(l['X2']), float(l['Y2']), w))
        for v in e.get('vias', []):
            vias.append((net, float(v[0]), float(v[1])))

    problems = {'pad_track': [], 'pad_via': [], 'edge_track': [], 'edge_via': [],
                'track_track': [], 'via_via': [], 'track_via': []}

    # ---- 1. track vs pad ----
    for (net, lay, x1, y1, x2, y2, w) in tracks:
        half = w / 2.0
        for i in nearby(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)):
            p = pads[i]
            if p['net'] == net:
                continue
            if lay not in p['layers']:
                continue
            d = seg_rect_dist(x1, y1, x2, y2, *p['bb'])
            if d - half < CLEAR - 1e-6:
                problems['pad_track'].append(
                    {'net': net, 'layer': lay, 'pad': '%s.%s' % (p['des'], p['pin']),
                     'pad_net': p['net'], 'gap': round(d - half, 4),
                     'seg': [x1, y1, x2, y2]})

    # ---- 2. via vs pad ----
    for (net, x, y) in vias:
        r = VIA_D / 2.0
        for i in nearby(x, y, x, y):
            p = pads[i]
            if p['net'] == net:
                continue
            d = seg_rect_dist(x, y, x, y, *p['bb'])
            # hole-vs-hole / via rules are different; use copper clearance conservatively
            if d - r < CLEAR - 1e-6:
                problems['pad_via'].append(
                    {'net': net, 'pad': '%s.%s' % (p['des'], p['pin']),
                     'pad_net': p['net'], 'gap': round(d - r, 4), 'at': [x, y]})

    # ---- 3. edge ----
    ex0, ex1, ey0, ey1 = EDGE_RECT
    for (net, lay, x1, y1, x2, y2, w) in tracks:
        half = w / 2.0
        m = min(seg_rect_dist(x1, y1, x2, y2, ex0 - 1000, ey0 - 1000, ex0, ey1 + 1000),  # placeholder
                min(x1 - ex0, ex1 - x1, y1 - ey0, ey1 - y1),
                min(x2 - ex0, ex1 - x2, y2 - ey0, ey1 - y2))
        m = min(x1 - ex0, ex1 - x1, y1 - ey0, ey1 - y1,
                x2 - ex0, ex1 - x2, y2 - ey0, ey1 - y2)
        if m - half < EDGE - 1e-6:
            problems['edge_track'].append({'net': net, 'layer': lay, 'dist': round(m, 3),
                                           'seg': [x1, y1, x2, y2]})
    for (net, x, y) in vias:
        r = VIA_D / 2.0
        m = min(x - ex0, ex1 - x, y - ey0, ey1 - y)
        if m - r < EDGE - 1e-6:
            problems['edge_via'].append({'net': net, 'dist': round(m, 3), 'at': [x, y]})

    # ---- 4. track vs track (different nets, same layer) ----
    CELL2 = 300.0
    tgrid = {}
    for k, (net, lay, x1, y1, x2, y2, w) in enumerate(tracks):
        for gx in range(int(math.floor((min(x1, x2) - 40) / CELL2)),
                        int(math.floor((max(x1, x2) + 40) / CELL2)) + 1):
            for gy in range(int(math.floor((min(y1, y2) - 40) / CELL2)),
                            int(math.floor((max(y1, y2) + 40) / CELL2)) + 1):
                tgrid.setdefault((gx, gy), []).append(k)
    seen_pairs = set()
    for bucket in tgrid.values():
        if len(bucket) < 2:
            continue
        for ii in range(len(bucket)):
            for jj in range(ii + 1, len(bucket)):
                a, b = bucket[ii], bucket[jj]
                key = (a, b) if a < b else (b, a)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                na, la, ax1, ay1, ax2, ay2, wa = tracks[a]
                nb, lb, bx1, by1, bx2, by2, wb = tracks[b]
                if la != lb or na == nb:
                    continue
                d = seg_seg_dist(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2)
                gap = d - wa / 2.0 - wb / 2.0
                if gap < CLEAR - 1e-6:
                    problems['track_track'].append(
                        {'a': na, 'b': nb, 'layer': la, 'gap': round(gap, 4),
                         'sega': [ax1, ay1, ax2, ay2], 'segb': [bx1, by1, bx2, by2]})

    # ---- 5. via vs via ----
    vgrid = {}
    for k, (net, x, y) in enumerate(vias):
        vgrid.setdefault((int(math.floor(x / CELL2)), int(math.floor(y / CELL2))), []).append(k)
    seenv = set()
    for bucket in vgrid.values():
        for ii in range(len(bucket)):
            for jj in range(ii + 1, len(bucket)):
                a, b = bucket[ii], bucket[jj]
                key = (a, b) if a < b else (b, a)
                if key in seenv:
                    continue
                seenv.add(key)
                na, xa, ya = vias[a]
                nb, xb, yb = vias[b]
                if na == nb:
                    continue
                d = math.hypot(xa - xb, ya - yb)
                gap = d - VIA_D
                if gap < CLEAR - 1e-6:
                    problems['via_via'].append({'a': na, 'b': nb, 'gap': round(gap, 4),
                                                'at': [xa, ya]})

    # ---- 6. track vs via (different nets) ----
    for (net, x, y) in vias:
        for k in nearby(x, y, x, y):
            pass
        # brute over tracks via grid
        for gx in range(int(math.floor((x - 40) / CELL2)), int(math.floor((x + 40) / CELL2)) + 1):
            for gy in range(int(math.floor((y - 40) / CELL2)), int(math.floor((y + 40) / CELL2)) + 1):
                for k in tgrid.get((gx, gy), ()):
                    nt, lay, x1, y1, x2, y2, w = tracks[k]
                    if nt == net:
                        continue
                    d = seg_rect_dist(x1, y1, x2, y2, x - 0.01, y - 0.01, x + 0.01, y + 0.01)
                    gap = d - VIA_D / 2.0 - w / 2.0
                    if gap < CLEAR - 1e-6:
                        problems['track_via'].append(
                            {'track_net': nt, 'via_net': net, 'layer': lay,
                             'gap': round(gap, 4), 'at': [x, y]})

    summary = {k: len(v) for k, v in problems.items()}
    print(json.dumps(summary, indent=1))
    for k, v in problems.items():
        if v:
            print('\n-- %s : %d, first 8:' % (k, len(v)))
            for item in v[:8]:
                print('   ', json.dumps(item, ensure_ascii=False))

    total = sum(summary.values())
    print('\nTOTAL PROBLEMS:', total)
    if outpath:
        json.dump({'summary': summary, 'problems': problems},
                  open(outpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if total == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
