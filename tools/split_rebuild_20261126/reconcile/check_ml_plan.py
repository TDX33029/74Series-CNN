#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent geometric acceptance for a routing plan (real pad geometry).

Checks:
  C1 track vs foreign-layer pad  >= 5.984 + 3 (half width)
  C2 track vs track (other net)  >= 10.02
  C3 track vs board edge         >= 13
  C4 every track end touches its own pad copper or another track end of same net
  C5 same-net connectivity (graph reachability)
"""
import json, math, sys, os, collections

W, H = 3937.008, 3228.3465
LID = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
CLEAR = 5.984
HALF = 3.0
PAD_MIN = CLEAR + HALF      # 8.984
TRK_MIN = 4.016 + 2 * HALF  # 10.016
EDGE_MIN = 13.0
CELL = 100.0


def pad_signed_dist(px, py, pad):
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    kind = sh[0]
    w, h = float(sh[1]), float(sh[2])
    deg = float(sh[3]) if len(sh) > 3 else float(pad.get('rotation', 0) or 0)
    th = math.radians(deg)
    dx, dy = px - pad['x'], py - pad['y']
    u = dx * math.cos(th) + dy * math.sin(th)
    v = -dx * math.sin(th) + dy * math.cos(th)
    if kind == 'RECT':
        qx = abs(u) - w / 2.0
        qy = abs(v) - h / 2.0
        return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)
    if kind in ('OVAL', 'ROUND'):
        a, b = w / 2.0, h / 2.0
        if a <= b:
            seg = max(b - a, 0.0)
            return math.hypot(abs(u), max(abs(v) - seg, 0.0)) - a
        seg = max(a - b, 0.0)
        return math.hypot(max(abs(u) - seg, 0.0), abs(v)) - b
    rx, ry = w / 2.0, h / 2.0
    if rx <= 0 or ry <= 0:
        return 1e9
    q = math.sqrt((u * u) / (rx * rx) + (v * v) / (ry * ry))
    if q <= 1.0:
        return 0.0
    return (q - 1.0) * min(rx, ry)


def seg_pad_dist(a, b, pad):
    """distance from segment to pad boundary; 0 if touching/inside."""
    # quick reject by bbox
    r = max(float((pad.get('shape') or ['X', pad.get('width', 10), pad.get('height', 10)])[1]),
            float((pad.get('shape') or ['X', 10, pad.get('height', 10)])[2])) / 2.0
    if min(a[0], b[0]) > pad['x'] + r + PAD_MIN or max(a[0], b[0]) < pad['x'] - r - PAD_MIN:
        return 1e9
    if min(a[1], b[1]) > pad['y'] + r + PAD_MIN or max(a[1], b[1]) < pad['y'] - r - PAD_MIN:
        return 1e9
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(4, min(64, int(L / 1.5) + 2))
    best = 1e9
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        d = pad_signed_dist(p[0], p[1], pad)
        if d < best:
            best = d
    return best


def seg_seg_dist(p1, p2, q1, q2):
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def pt_seg(p, a, b):
        dx = b[0] - a[0]; dy = b[1] - a[1]
        l2 = dx * dx + dy * dy
        if l2 <= 0:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))
    d1 = cross(q1, q2, p1); d2 = cross(q1, q2, p2)
    d3 = cross(p1, p2, q1); d4 = cross(p1, p2, q2)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return 0.0
    return min(pt_seg(p1, q1, q2), pt_seg(p2, q1, q2), pt_seg(q1, p1, p2), pt_seg(q2, p1, p2))


def main():
    dump = json.load(open(sys.argv[1] if len(sys.argv) > 1 else '.work/auth/b1_dump_20261201.json', encoding='utf-8'))
    plan = json.load(open(sys.argv[2] if len(sys.argv) > 2 else '.work/auth/b1_ml_plan.json', encoding='utf-8'))
    out = sys.argv[3] if len(sys.argv) > 3 else '.work/auth/b1_ml_check.json'

    pads = []
    for c in dump['components']:
        for p in c['pads']:
            p = dict(p); p['des'] = c['designator']; p['padnum'] = p.get('padNumber') or p.get('pad')
            pads.append(p)

    lines = []
    for e in plan:
        net = e.get('net') or ''
        for s in e.get('lines') or []:
            ln = s.get('Layer') if 'Layer' in s else s.get('layer')
            lines.append({'net': net, 'layer': LID.get(ln, ln),
                          'a': (float(s['X1']), float(s['Y1'])), 'b': (float(s['X2']), float(s['Y2']))})

    # spatial grid keyed by layer
    gpads = collections.defaultdict(list)
    for p in pads:
        ls = [1, 2, 15, 16, 17, 18] if p.get('layer') == 12 else [p.get('layer')]
        r = max(float((p.get('shape') or ['X', p.get('width', 10), p.get('height', 10)])[1]),
                float((p.get('shape') or ['X', 10, p.get('height', 10)])[2])) / 2.0
        for L in ls:
            if L not in LID.values():
                continue
            for cx in range(int((p['x'] - r - PAD_MIN) // CELL), int((p['x'] + r + PAD_MIN) // CELL) + 1):
                for cy in range(int((p['y'] - r - PAD_MIN) // CELL), int((p['y'] + r + PAD_MIN) // CELL) + 1):
                    gpads[(L, cx, cy)].append(p)

    glines = collections.defaultdict(list)
    for i, ln in enumerate(lines):
        for cx in range(int(min(ln['a'][0], ln['b'][0]) // CELL), int(max(ln['a'][0], ln['b'][0]) // CELL) + 1):
            for cy in range(int(min(ln['a'][1], ln['b'][1]) // CELL), int(max(ln['a'][1], ln['b'][1]) // CELL) + 1):
                glines[(ln['layer'], cx, cy)].append(i)

    pad_viol, trk_viol, edge_viol = [], [], []
    seen_pairs = set()
    for i, ln in enumerate(lines):
        L = ln['layer']
        a, b = ln['a'], ln['b']
        m = min(a[0], b[0], a[1], b[1], W - a[0], W - b[0], H - a[1], H - b[1])
        if m < EDGE_MIN:
            edge_viol.append({'net': ln['net'], 'layer': L, 'a': a, 'b': b, 'edge': round(m, 3)})
        seen = set()
        for cx in range(int(min(a[0], b[0]) // CELL), int(max(a[0], b[0]) // CELL) + 1):
            for cy in range(int(min(a[1], b[1]) // CELL), int(max(a[1], b[1]) // CELL) + 1):
                for p in gpads.get((L, cx, cy), []):
                    if id(p) in seen:
                        continue
                    seen.add(id(p))
                    if p.get('net') and ln['net'] and p['net'] == ln['net']:
                        continue
                    d = seg_pad_dist(a, b, p)
                    if d < PAD_MIN:
                        pad_viol.append({'net': ln['net'], 'layer': L, 'seg': [a, b],
                                         'pad': f"{p['des']}.{p['padnum']}", 'padnet': p.get('net'),
                                         'dist': round(d, 3), 'padxy': [p['x'], p['y']]})
                for j in glines.get((L, cx, cy), []):
                    if j <= i:
                        continue
                    pair = (i, j)
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    o = lines[j]
                    if o['net'] and ln['net'] and o['net'] == ln['net']:
                        continue
                    d = seg_seg_dist(a, b, o['a'], o['b'])
                    if d < TRK_MIN:
                        trk_viol.append({'net': ln['net'], 'other': o['net'], 'layer': L,
                                         'dist': round(d, 3), 'seg': [a, b], 'oseg': [o['a'], o['b']]})

    # connectivity: each track end must sit on its own pad or another same-net track end
    by_net = collections.defaultdict(list)
    for i, ln in enumerate(lines):
        by_net[ln['net']].append(i)
    ends = collections.defaultdict(list)
    for i, ln in enumerate(lines):
        ends[ln['net']].append((i, ln['a']))
        ends[ln['net']].append((i, ln['b']))
    dangling = []
    for e in plan:
        net = e.get('net') or ''
        if not e.get('lines'):
            continue
        idxs = by_net.get(net, [])
        if not idxs:
            continue
        netpads = [p for p in pads if p.get('net') == net]
        for i in idxs:
            ln = lines[i]
            for tag, pt in (('a', ln['a']), ('b', ln['b'])):
                # own pad?
                onpad = False
                for p in netpads:
                    if p.get('layer') != 12 and p.get('layer') != ln['layer']:
                        continue
                    if pad_signed_dist(pt[0], pt[1], p) <= 0.05:
                        onpad = True
                        break
                if onpad:
                    continue
                # another same-net track end?
                near = False
                for j in idxs:
                    if j == i:
                        continue
                    for q in (lines[j]['a'], lines[j]['b']):
                        if abs(q[0] - pt[0]) < 0.3 and abs(q[1] - pt[1]) < 0.3:
                            near = True
                            break
                    if near:
                        break
                # a TH pad of same net can also bridge any layer
                if not near:
                    for p in netpads:
                        if p.get('layer') == 12 and pad_signed_dist(pt[0], pt[1], p) <= 0.05:
                            near = True
                            break
                if not near:
                    dangling.append({'net': net, 'layer': ln['layer'], 'end': tag, 'pt': pt})

    # graph reachability per net (pad-aware: two track ends landing inside the
    # same pad of this net are electrically joined even if grid nodes differ)
    pads_by_net = collections.defaultdict(list)
    for p in pads:
        if p.get('net'):
            pads_by_net[p['net']].append(p)

    def endpoint_node(net, pt, layer):
        for k, p in enumerate(pads_by_net.get(net, [])):
            if p.get('layer') != 12 and p.get('layer') != layer:
                continue
            if pad_signed_dist(pt[0], pt[1], p) <= 0.05:
                return ('P', k)
        return ('C', round(pt[0], 1), round(pt[1], 1))

    disconn = []
    for net, idxs in by_net.items():
        if len(idxs) <= 1:
            continue
        par = {}

        def find(a):
            par.setdefault(a, a)
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                par[ra] = rb

        seg_node = {}
        for i in idxs:
            ln = lines[i]
            na = endpoint_node(net, ln['a'], ln['layer'])
            nb = endpoint_node(net, ln['b'], ln['layer'])
            union(na, nb)
            seg_node[i] = na
        comp = len({find(seg_node[i]) for i in idxs})
        if comp > 1:
            disconn.append({'net': net, 'segments': len(idxs), 'components': comp})

    print(f'lines={len(lines)} pads={len(pads)}')
    print(f'C1 track-pad violations : {len(pad_viol)}')
    print(f'C2 track-track violations: {len(trk_viol)}')
    print(f'C3 edge violations       : {len(edge_viol)}')
    print(f'C4 dangling ends         : {len(dangling)}')
    print(f'C5 disconnected nets     : {len(disconn)}')
    for v in pad_viol[:8]:
        print('  PAD', v)
    for v in trk_viol[:8]:
        print('  TRK', v)
    for v in edge_viol[:5]:
        print('  EDGE', v)
    for v in dangling[:10]:
        print('  DANGLE', v)
    for v in disconn[:10]:
        print('  DISC', v)
    json.dump({'pad_viol': pad_viol, 'trk_viol': trk_viol, 'edge_viol': edge_viol,
               'dangling': dangling, 'disconn': disconn, 'lines': len(lines)},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
