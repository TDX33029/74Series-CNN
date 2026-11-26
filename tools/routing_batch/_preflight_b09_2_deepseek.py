#!/usr/bin/env python3
"""Offline pre-flight: does the DeepSeek plan keep clearance from EXISTING copper?

Pure geometry, no EDA access. For every plan segment/via, compute min distance to
(a) existing tracks of OTHER nets on the same layer, (b) pads/vias of OTHER nets,
and (c) board edge. Report anything below the live rules:
  clearance (track-to-pad) = 5.98 mil, clearanceTrackTrack = 4.02 mil,
  copperToEdge = 10 mil, track width 10 mil, via diameter 24.02 mil.

Usage:
  python -I tools/routing_batch/_preflight_b09_2_deepseek.py \
      <before_dump.json> <plan.json> <out.json>
"""
import json
import math
import sys

EPS = 1e-9


def seg_seg_dist(p1, p2, p3, p4):
    """Minimum distance between two 2D segments (closed form)."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    ux, uy = x2 - x1, y2 - y1
    vx, vy = x4 - x3, y4 - y3
    wx, wy = x1 - x3, y1 - y3
    a = ux * ux + uy * uy
    b = ux * vx + uy * vy
    c = vx * vx + vy * vy
    d = ux * wx + uy * wy
    e = vx * wx + vy * wy
    D = a * c - b * b
    if a <= EPS and c <= EPS:
        return math.hypot(x1 - x3, y1 - y3)
    if a <= EPS:
        s = 0.0
        t = e / c if c > EPS else 0.0
    elif c <= EPS:
        t = 0.0
        s = -d / a
    else:
        if D <= EPS:
            s = 0.0
            t = e / c if c > EPS else 0.0
        else:
            s = (b * e - c * d) / D
            t = (a * e - b * d) / D
    s = min(1.0, max(0.0, s))
    t = min(1.0, max(0.0, t))
    # refine: clamp t given s and vice versa, one more pass
    px, py = x1 + s * ux, y1 + s * uy
    qx, qy = x3 + t * vx, y3 + t * vy
    # exact clamp iteration
    for _ in range(2):
        s = 0.0 if a <= EPS else min(1.0, max(0.0, ((qx - x1) * ux + (qy - y1) * uy) / a))
        px, py = x1 + s * ux, y1 + s * uy
        t = 0.0 if c <= EPS else min(1.0, max(0.0, ((px - x3) * vx + (py - y3) * vy) / c))
        qx, qy = x3 + t * vx, y3 + t * vy
    return math.hypot(px - qx, py - qy)


def seg_point_dist(p1, p2, q):
    x1, y1 = p1
    x2, y2 = p2
    qx, qy = q
    ux, uy = x2 - x1, y2 - y1
    a = ux * ux + uy * uy
    if a <= EPS:
        return math.hypot(qx - x1, qy - y1)
    t = min(1.0, max(0.0, ((qx - x1) * ux + (qy - y1) * uy) / a))
    return math.hypot(qx - (x1 + t * ux), qy - (y1 + t * uy))


def bbox_seg(p1, p2):
    return (min(p1[0], p2[0]), min(p1[1], p2[1]),
            max(p1[0], p2[0]), max(p1[1], p2[1]))


def bbox_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def main():
    dump_p, plan_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(dump_p, encoding='utf-8'))
    plan = json.load(open(plan_p, encoding='utf-8'))
    rules = dump.get('rules') or {}
    clr = float(rules.get('clearanceMil') or 5.98)
    clr_tt = float(rules.get('clearanceTrackTrackMil') or 4.02)
    edge = float(rules.get('copperToEdgeMil') or 10)
    via_d = float(rules.get('viaDiameterMil') or 24.02)
    tw = float(rules.get('trackWidthMil') or 10)

    plan_nets = {e.get('net') for e in plan}
    cu = dump.get('copper') or {}

    # existing copper, by layer, excluding plan nets
    ex_lines = []
    for ln in cu.get('lines') or []:
        net = (ln.get('net') or '').strip()
        if not net or net in plan_nets:
            continue
        ex_lines.append((ln.get('layer'), (ln['startX'], ln['startY']),
                         (ln['endX'], ln['endY']), net))
    ex_vias = []
    for v in cu.get('vias') or []:
        net = (v.get('net') or '').strip()
        if not net or net in plan_nets:
            continue
        ex_vias.append((v.get('layer'), (v['x'], v['y']), net))

    # pads of all components (each pad belongs to its net)
    pads = []
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            net = (p.get('net') or '').strip()
            if not net or net in plan_nets:
                continue
            pads.append((p.get('layer'), (p['x'], p['y']), p.get('w'), p.get('h'), net,
                         c.get('des'), p.get('num')))

    print('existing: %d lines, %d vias, %d pads (other nets)' %
          (len(ex_lines), len(ex_vias), len(pads)), flush=True)

    # index existing lines/vias/pads by layer
    by_layer_lines = {}
    for L, a, b, n in ex_lines:
        by_layer_lines.setdefault(L, []).append((bbox_seg(a, b), a, b, n))
    by_layer_vias = {}
    for L, pt, n in ex_vias:
        by_layer_vias.setdefault(L, []).append((pt, n))
    by_layer_pads = {}
    for L, pt, w, h, n, des, num in pads:
        r = max(w or 0, h or 0) / 2.0
        by_layer_pads.setdefault(L, []).append((pt, r, n, des, num))

    LMAP = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}

    # plan layer index -> easyeda layer id. Dump uses ids 1,2,15..18.
    ex_layer_ids = set()
    for ln in cu.get('lines') or []:
        ex_layer_ids.add(ln.get('layer'))
    print('dump copper layer ids: %s' % sorted(ex_layer_ids), flush=True)

    hits = []
    checked = 0
    for ent in plan:
        net = ent.get('net')
        pvias = ent.get('vias') or []
        for l in ent.get('lines') or []:
            L = LMAP.get(l['Layer'], l['Layer'])
            a = (float(l['X1']), float(l['Y1']))
            b = (float(l['X2']), float(l['Y2']))
            ab = bbox_seg(a, b)
            hw = tw / 2.0
            for bb, c, d, onet in by_layer_lines.get(L, []):
                need = clr_tt
                if bbox_gap(ab, bb) >= need:
                    continue
                dd = seg_seg_dist(a, b, c, d)
                checked += 1
                if dd < need - 1e-6:
                    hits.append({'kind': 'track-track', 'net': net, 'other': onet,
                                 'layer': L, 'dist': round(dd, 3), 'need': need,
                                 'seg': [a, b]})
            for pt, r, onet, des, num in by_layer_pads.get(L, []):
                need = clr + r
                if math.hypot(pt[0] - (a[0] + b[0]) / 2, pt[1] - (a[1] + b[1]) / 2) > \
                        (math.hypot(b[0] - a[0], b[1] - a[1]) / 2 + need + 1):
                    continue
                dd = seg_point_dist(a, b, pt)
                checked += 1
                if dd < need - 1e-6:
                    hits.append({'kind': 'track-pad', 'net': net, 'other': onet,
                                 'otherdes': des, 'otherpin': num, 'layer': L,
                                 'dist': round(dd, 3), 'need': round(need, 3),
                                 'seg': [a, b], 'pad': pt})
            for pt, onet in by_layer_vias.get(L, []):
                need = clr_tt + via_d / 2.0 - tw / 2.0
                dd = seg_point_dist(a, b, pt)
                checked += 1
                if dd < need - 1e-6:
                    hits.append({'kind': 'track-via', 'net': net, 'other': onet,
                                 'layer': L, 'dist': round(dd, 3), 'need': round(need, 3),
                                 'seg': [a, b], 'via': pt})
        for v in pvias:
            vx, vy = float(v[0]), float(v[1])
            for L in (1, 15):
                for bb, c, d, onet in by_layer_lines.get(L, []):
                    need = clr_tt + via_d / 2.0 - tw / 2.0
                    if bbox_gap((vx, vy, vx, vy), bb) >= need:
                        continue
                    dd = seg_point_dist(c, d, (vx, vy))
                    checked += 1
                    if dd < need - 1e-6:
                        hits.append({'kind': 'via-track', 'net': net, 'other': onet,
                                     'layer': L, 'dist': round(dd, 3),
                                     'need': round(need, 3), 'via': [vx, vy]})
            for pt, r, onet, des, num in by_layer_pads.get(1, []):
                need = clr + r + via_d / 2.0 - tw / 2.0
                dd = math.hypot(vx - pt[0], vy - pt[1])
                checked += 1
                if dd < need - 1e-6:
                    hits.append({'kind': 'via-pad', 'net': net, 'other': onet,
                                 'otherdes': des, 'otherpin': num, 'layer': 1,
                                 'dist': round(dd, 3), 'need': round(need, 3),
                                 'via': [vx, vy], 'pad': pt})

    # edge check
    ol = dump.get('outline') or {}
    bbox = ol.get('bbox') or {}
    edge_hits = []
    if bbox:
        minX, minY = bbox['minX'], bbox['minY']
        maxX, maxY = bbox['maxX'], bbox['maxY']
        for ent in plan:
            for l in ent.get('lines') or []:
                for X, Y in ((float(l['X1']), float(l['Y1'])), (float(l['X2']), float(l['Y2']))):
                    m = min(X - minX, maxX - X, Y - minY, maxY - Y)
                    if m < edge + tw / 2 - 1e-6:
                        edge_hits.append({'net': ent['net'], 'pt': [X, Y], 'margin': round(m, 3)})

    res = {'plan_nets': len(plan_nets), 'checks': checked,
           'hits': len(hits), 'hits_detail': hits[:200],
           'edge_hits': len(edge_hits), 'edge_detail': edge_hits[:50],
           'rules': {'clearance': clr, 'clearanceTrackTrack': clr_tt,
                     'copperToEdge': edge, 'trackWidth': tw, 'viaDiameter': via_d}}
    json.dump(res, open(out_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('checked %d proximity pairs; hits=%d edge_hits=%d' %
          (checked, len(hits), len(edge_hits)), flush=True)
    import collections
    k = collections.Counter(h['kind'] for h in hits)
    print('hit kinds:', dict(k), flush=True)
    for h in hits[:10]:
        print('  ', h, flush=True)
    print('RESULT:', 'PASS' if not hits and not edge_hits else 'FAIL', flush=True)


if __name__ == '__main__':
    main()
