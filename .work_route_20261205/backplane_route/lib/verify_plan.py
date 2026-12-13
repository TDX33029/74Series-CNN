#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent offline verification of a routing plan against the PCB dump."""
import json, io, math, sys, argparse
from collections import defaultdict
from shapely.geometry import Point, LineString, box, Polygon
from shapely.affinity import rotate, translate

try:      # Python 3.8 / 重定向到文件时无 reconfigure（云端实测）
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except (AttributeError, ValueError):
    pass

LAYER_IDS = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
TRACK_W = 6.0
PAD_CLR = 5.98
TRACK_CLR = 4.02
VIA_TRACK_CLR = 5.98   # real DRC rule: via<->track = 0.152mm
EDGE_CLR = 11.8
EPS = 1e-3


def pad_polygon(p):
    """Pad copper in board coords.

    The dump's `width`/`height` are the ALREADY-ROTATED extents (verified on
    U132.14: width=68.9/h=55.1 with rotation=90, matching component bbox
    319.95..699.9).  `shape` carries the unrotated dims.  Never rotate again.
    """
    sh = p['shape']
    kind = sh[0]
    w = float(p.get('width') or sh[1])
    h = float(p.get('height') or sh[2])
    if p.get('width') is None and (p.get('rotation') or 0) % 180 == 90:
        w, h = h, w
    cx, cy = p['x'], p['y']
    if kind == 'ELLIPSE':
        if abs(w - h) < 1e-9:
            g = Point(cx, cy).buffer(w / 2.0, resolution=64)
        elif w >= h:
            seg = (w - h) / 2.0
            g = LineString([(cx - seg, cy), (cx + seg, cy)]).buffer(h / 2.0, cap_style=1, resolution=32)
        else:
            seg = (h - w) / 2.0
            g = LineString([(cx, cy - seg), (cx, cy + seg)]).buffer(w / 2.0, cap_style=1, resolution=32)
    elif kind == 'OVAL':
        if w >= h:
            r = h / 2.0
            seg = (w - h) / 2.0
            g = LineString([(cx - seg, cy), (cx + seg, cy)]).buffer(r, cap_style=1, resolution=32)
        else:
            r = w / 2.0
            seg = (h - w) / 2.0
            g = LineString([(cx, cy - seg), (cx, cy + seg)]).buffer(r, cap_style=1, resolution=32)
    else:
        g = box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return g


def seg_line(s):
    return LineString([(s['X1'], s['Y1']), (s['X2'], s['Y2'])])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', default='.work_b04r_route_20261202/b1_dump.json')
    ap.add_argument('--plan', default='.work_b04r_route_20261202/plan_v3.json')
    ap.add_argument('--out', default='.work_b04r_route_20261202/verify_v3.json')
    args = ap.parse_args()

    d = json.load(io.open(args.dump, encoding='utf-8'))
    plan = json.load(io.open(args.plan, encoding='utf-8'))
    comps = {c['designator']: c for c in d['components']}
    pads = []
    net_pads = defaultdict(list)
    for c in d['components']:
        for p in c.get('pads', []):
            rec = dict(p)
            rec['des'] = c['designator']
            pads.append(rec)
            net_pads[p.get('net') or ''].append(rec)

    errors = []
    warnings = []
    per_net = {}
    total_segs = 0

    # 1) geometry rule: H/V/45 only
    for entry in plan:
        n = entry['net']
        for s in entry.get('lines', []):
            dx = abs(s['X2'] - s['X1'])
            dy = abs(s['Y2'] - s['Y1'])
            if not (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-3):
                errors.append(f'{n}: non-45 segment {s}')
            if s['Layer'] not in LAYER_IDS:
                errors.append(f'{n}: bad plan layer {s["Layer"]}')
            if math.hypot(dx, dy) < 1e-6:
                errors.append(f'{n}: zero-length segment {s}')
            total_segs += 1
        if entry.get('vias'):
            warnings.append(f'{n}: plan has {len(entry["vias"])} vias')

    # 1b) corner check: no turn sharper than 45 degrees between same-layer segments
    #     (a shared endpoint inside a pad is a branch junction, not a trace corner)
    for entry in plan:
        n = entry.get('net')
        if entry.get('failed'):
            continue
        lines = entry.get('lines', [])
        # map endpoint -> list of (segment index, other point, direction)
        ends = {}
        for si, sg in enumerate(lines):
            for (x, y, ox, oy) in ((sg['X1'], sg['Y1'], sg['X2'], sg['Y2']),
                                   (sg['X2'], sg['Y2'], sg['X1'], sg['Y1'])):
                # direction pointing AWAY from this endpoint (orientation-free)
                ends.setdefault((round(x, 3), round(y, 3), sg['Layer']), []).append(
                    (si, math.atan2(oy - y, ox - x)))
        for key, items in ends.items():
            x, y, L = key
            if len(items) < 2:
                continue
            if len(items) > 2:
                continue
            # away-directions: straight-through gives d=180 (bend 0),
            # a 45-degree bend gives d=135.  same ray (d=0) is overlapping copper.
            d0 = abs((items[0][1] - items[1][1] + math.pi) % (2 * math.pi) - math.pi)
            if d0 < 1e-6:
                continue
            # is this point inside a pad of this net (junction)?
            inpad = False
            for p in net_pads.get(n, []):
                if p['layer'] == 12 or p['layer'] == LAYER_IDS[L]:
                    if pad_polygon(p).buffer(0.5).contains(Point(x, y)):
                        inpad = True
                        break
            if inpad:
                continue
            for a in range(len(items)):
                for b in range(a + 1, len(items)):
                    d = abs((items[a][1] - items[b][1] + math.pi) % (2 * math.pi) - math.pi)
                    bend = math.pi - d
                    if bend > math.pi / 4 + 1e-6:
                        errors.append(f'{n}: {math.degrees(bend):.0f}-degree bend at ({x},{y}) L{LAYER_IDS[L]}')

    # 2) pad endpoint coverage per net
    for entry in plan:
        n = entry['net']
        if entry.get('failed'):
            continue
        lines = entry.get('lines', [])
        if not lines:
            errors.append(f'{n}: empty but not failed')
            continue
        ends = []
        for s in lines:
            ends.append((s['X1'], s['Y1'], s['Layer']))
            ends.append((s['X2'], s['Y2'], s['Layer']))
        via_pts = [(float(x), float(y)) for (x, y) in entry.get('vias', [])]
        missing = []
        for p in net_pads[n]:
            lidx = p['layer']
            cand_layers = set(range(6)) if lidx == 12 else ({0} if lidx == 1 else {1})
            poly = pad_polygon(p).buffer(0.5)
            # pad is reached if a segment endpoint lies inside its copper
            hit = False
            for (x, y, L) in ends:
                if L in cand_layers and poly.contains(Point(x, y)):
                    hit = True
                    break
            if not hit:
                for (x, y) in via_pts:
                    if poly.contains(Point(x, y)):
                        hit = True
                        break
            if not hit:
                # also accept a segment crossing the pad copper
                for s in lines:
                    if s['Layer'] not in cand_layers:
                        continue
                    if seg_line(s).intersects(poly):
                        hit = True
                        break
            if not hit:
                missing.append(f"{p['des']}.{p.get('padNumber')}")
        if missing:
            errors.append(f'{n}: pads not reached: {missing}')
        per_net[n] = dict(pads=len(net_pads[n]), segs=len(lines), missing=missing)

    # 3) clearance checks (independent shapely)
    # track vs pad of other net, on layers where pad exists
    pad_polys = {}
    for i, p in enumerate(pads):
        pad_polys[i] = pad_polygon(p)

    # bucket pads by grid for speed
    CELL = 200.0
    bucket = defaultdict(list)
    for i, p in enumerate(pads):
        gx = int(p['x'] // CELL)
        gy = int(p['y'] // CELL)
        bucket[(gx, gy)].append(i)

    def nearby_pads(x, y, rad=200.0):
        gx = int(x // CELL)
        gy = int(y // CELL)
        out = []
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                out.extend(bucket.get((gx + a, gy + b), []))
        return out

    entries_hw = {e['net']: float(e.get('width') or 6.0) / 2.0 for e in plan}
    min_pad_clear = 1e9
    min_trk_clear = 1e9
    min_edge_clear = 1e9
    for entry in plan:
        n = entry['net']
        hw = float(entry.get('width') or 6.0) / 2.0
        for s in entry.get('lines', []):
            L = LAYER_IDS[s['Layer']]
            line = seg_line(s)
            # edge
            for (ex, ey) in ((s['X1'], s['Y1']), (s['X2'], s['Y2'])):
                de = min(ex, 12598.4252 - ex, ey, 3937.0079 - ey)
                min_edge_clear = min(min_edge_clear, de - hw)
            # pads
            for i in nearby_pads((s['X1'] + s['X2']) / 2, (s['Y1'] + s['Y2']) / 2):
                p = pads[i]
                if (p.get('net') or '') == n:
                    continue
                if p['layer'] == 12:
                    layers = set(LAYER_IDS.values())   # TH pad spans ALL copper layers (1,2,15,16,17,18) — NOT 1..6 (K131)
                elif p['layer'] == 1:
                    layers = {1}
                elif p['layer'] == 2:
                    layers = {2}
                else:
                    continue
                if L not in layers:
                    continue
                dist = line.distance(pad_polys[i]) - hw
                min_pad_clear = min(min_pad_clear, dist)
                if dist < PAD_CLR - EPS:
                    errors.append(f'{n}: track-pad clearance {dist:.3f} < {PAD_CLR} vs {p["des"]}.{p.get("padNumber")}')
    # track vs track (different nets, same layer)
    trk_by_layer = defaultdict(list)
    for entry in plan:
        n = entry['net']
        for s in entry.get('lines', []):
            trk_by_layer[LAYER_IDS[s['Layer']]].append((n, seg_line(s)))
    for L, items in trk_by_layer.items():
        # brute force with simple bbox prefilter
        for i in range(len(items)):
            ni, li = items[i]
            for j in range(i + 1, len(items)):
                nj, lj = items[j]
                if ni == nj:
                    continue
                if not li.buffer(20).intersects(lj):
                    continue
                dist = li.distance(lj) - ((entries_hw.get(ni, 3.0)) + (entries_hw.get(nj, 3.0)))
                min_trk_clear = min(min_trk_clear, dist)
                if dist < TRACK_CLR - EPS:
                    errors.append(f'{ni}/{nj}: track-track clearance {dist:.3f} < {TRACK_CLR} on L{L}')

    # 4) via legality
    from shapely.geometry import Point as _P
    VIA_R = 12.01
    VIA_D = 24.02
    all_vias = []
    for entry in plan:
        for (x, y) in entry.get('vias', []):
            all_vias.append((entry['net'], float(x), float(y)))
    min_via_pad = 1e9
    min_via_trk = 1e9
    min_via_via = 1e9
    min_via_edge = 1e9
    # via in pad (any pad, even same net) is a manufacturing defect
    for (n, x, y) in all_vias:
        for i in nearby_pads(x, y):
            poly = pad_polys[i]
            if poly.contains(_P(x, y)):
                errors.append(f'{n}: via inside pad {pads[i]["des"]}.{pads[i].get("padNumber")}')
        for i in nearby_pads(x, y):
            p = pads[i]
            if (p.get('net') or '') == n:
                continue
            if p['layer'] == 12:
                layers = set(LAYER_IDS.values())   # TH pad spans ALL copper layers (1,2,15,16,17,18) — NOT 1..6 (K131)
            elif p['layer'] == 1:
                layers = {1}
            elif p['layer'] == 2:
                layers = {2}
            else:
                continue
            d = _P(x, y).distance(pad_polys[i]) - VIA_R
            min_via_pad = min(min_via_pad, d)
            if d < PAD_CLR - EPS:
                errors.append(f'{n}: via-pad clearance {d:.3f} < {PAD_CLR} vs {p["des"]}.{p.get("padNumber")}')
        # via vs other-net tracks on every layer
        for L, items in trk_by_layer.items():
            for (nt, ln) in items:
                if nt == n:
                    continue
                if ln.distance(_P(x, y)) > 40:
                    continue
                d = ln.distance(_P(x, y)) - VIA_R - entries_hw.get(nt, 3.0)
                min_via_trk = min(min_via_trk, d)
                if d < VIA_TRACK_CLR - EPS:
                    errors.append(f'{n}: via-track clearance {d:.3f} < {VIA_TRACK_CLR} on L{L}')
        de = min(x, 12598.4252 - x, y, 3937.0079 - y) - VIA_R
        min_via_edge = min(min_via_edge, de)
        if de < EDGE_CLR - EPS:
            errors.append(f'{n}: via-edge clearance {de:.3f} < {EDGE_CLR}')
    for i in range(len(all_vias)):
        ni, xi, yi = all_vias[i]
        for j in range(i + 1, len(all_vias)):
            nj, xj, yj = all_vias[j]
            dist = math.hypot(xi - xj, yi - yj) - VIA_D
            min_via_via = min(min_via_via, dist)
            if dist < 5.98 - EPS:
                errors.append(f'{ni}/{nj}: via-via clearance {dist:.3f} < 5.98')
    # each via must have copper on at least two layers at that point
    for entry in plan:
        lines = entry.get('lines', [])
        for (vx, vy) in entry.get('vias', []):
            hit_layers = set()
            for s in lines:
                # the via may sit at a segment endpoint OR on the segment body
                if seg_line(s).distance(Point(vx, vy)) <= TRACK_W / 2 + 1e-6:
                    hit_layers.add(s['Layer'])
            if len(hit_layers) < 2:
                errors.append(f'{entry["net"]}: via ({vx},{vy}) touches layers {sorted(hit_layers)}')

    out = dict(
        plan=args.plan,
        routed_nets=sum(1 for e in plan if not e.get('failed') and e.get('lines')),
        failed=[e['net'] for e in plan if e.get('failed')],
        total_segments=total_segs,
        min_pad_clearance=round(min_pad_clear, 3),
        min_track_clearance=round(min_trk_clear, 3),
        min_edge_clearance=round(min_edge_clear, 3),
        vias=len(all_vias),
        min_via_pad=round(min_via_pad, 3),
        min_via_track=round(min_via_trk, 3),
        min_via_via=round(min_via_via, 3),
        min_via_edge=round(min_via_edge, 3),
        errors=errors,
        warnings=warnings,
        per_net=per_net,
    )
    json.dump(out, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ('routed_nets', 'failed', 'total_segments',
                                         'min_pad_clearance', 'min_track_clearance',
                                         'min_edge_clearance', 'vias', 'min_via_pad',
                                         'min_via_track', 'min_via_via', 'min_via_edge')},
                                         ensure_ascii=False, indent=1))
    print('errors:', len(errors))
    for e in errors[:20]:
        print('  ', e)
    print('warnings:', len(warnings))
    for w in warnings[:10]:
        print('  ', w)


if __name__ == '__main__':
    main()
