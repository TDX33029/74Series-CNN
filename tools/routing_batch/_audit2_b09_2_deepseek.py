#!/usr/bin/env python3
"""Corrected offline audit for B09-2_FC2 DeepSeek plan.

Fixes vs the first pre-flight attempt:
  * pad fields are 'width'/'height' (NOT w/h); layer 12 = through-hole (all layers)
  * vias are through-vias: they span every layer
  * clearance is computed edge-to-edge with real radii (track 10mil -> r=5,
    via dia 24mil -> r=12), which is what EasyEDA DRC reports

Outputs
  1) connectivity: are all pads of each target net joined by the plan's copper?
  2) clearance: plan copper vs existing copper, per category, with the exact
     offending pairs so the report can name nets.

Usage:
  python -I tools/routing_batch/_audit2_b09_2_deepseek.py <before_dump.json> <plan.json> <out.json>
"""
import json
import math
import sys
from collections import Counter, defaultdict

EPS = 1e-9
LMAP = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
TH_LAYER = 12  # dump uses 12 for through-hole pads


def pt_seg_dist(q, p1, p2):
    x1, y1 = p1
    x2, y2 = p2
    qx, qy = q
    ux, uy = x2 - x1, y2 - y1
    a = ux * ux + uy * uy
    if a <= EPS:
        return math.hypot(qx - x1, qy - y1)
    t = min(1.0, max(0.0, ((qx - x1) * ux + (qy - y1) * uy) / a))
    return math.hypot(qx - (x1 + t * ux), qy - (y1 + t * uy))


def seg_seg_dist(p1, p2, p3, p4):
    """Approximate min distance between two segments (endpoint + clamp checks)."""
    if segs_intersect(p1, p2, p3, p4):
        return 0.0
    return min(pt_seg_dist(p1, p3, p4), pt_seg_dist(p2, p3, p4),
               pt_seg_dist(p3, p1, p2), pt_seg_dist(p4, p1, p2))


def segs_intersect(p1, p2, p3, p4):
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1, d2 = cross(p3, p4, p1), cross(p3, p4, p2)
    d3, d4 = cross(p1, p2, p3), cross(p1, p2, p4)
    if ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and \
       ((d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS)):
        return True
    return False


def pad_rect_corners(p):
    """Axis-aligned rect for the pad, honouring rotation for the extents."""
    w = float(p.get('width') or 0)
    h = float(p.get('height') or 0)
    rot = float(p.get('rotation') or 0) % 180.0
    if abs(rot - 90.0) < 1e-6:
        w, h = h, w
    x, y = float(p['x']), float(p['y'])
    return [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2),
            (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]


def seg_rect_dist(a, b, p):
    c = pad_rect_corners(p)
    best = 1e18
    for i in range(4):
        best = min(best, seg_seg_dist(a, b, c[i], c[(i + 1) % 4]))
    # inside test
    if min(x for x, _ in c) <= (a[0] + b[0]) / 2 <= max(x for x, _ in c):
        pass
    return best


def pad_spans_layer(p, layer):
    lay = p.get('layer')
    if lay is None or lay == TH_LAYER:
        return True
    return lay == layer


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def uni(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def main():
    dump_p, plan_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(dump_p, encoding='utf-8'))
    plan = json.load(open(plan_p, encoding='utf-8'))
    rules = dump.get('rules') or {}
    CLR = float(rules.get('clearanceMil') or 5.98)
    CLR_TT = float(rules.get('clearanceTrackTrackMil') or 4.02)
    VIA_D = float(rules.get('viaDiameterMil') or 24.02)
    TW = float(rules.get('trackWidthMil') or 10)
    tr = TW / 2.0
    vr = VIA_D / 2.0

    plan_by_net = {e['net']: e for e in plan}
    plan_nets = set(plan_by_net)

    pads_by_net = defaultdict(list)
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            n = (p.get('net') or '').strip()
            if n in plan_nets:
                pads_by_net[n].append({**p, 'des': c.get('designator')})

    # ---------------- 1) connectivity ----------------
    conn = {}
    details = {}
    for net in sorted(plan_nets):
        ent = plan_by_net[net]
        segs = [{'L': LMAP.get(l['Layer'], l['Layer']),
                 'a': (float(l['X1']), float(l['Y1'])),
                 'b': (float(l['X2']), float(l['Y2']))}
                for l in ent.get('lines') or []]
        vias = [(float(v[0]), float(v[1])) for v in ent.get('vias') or []]
        pads = pads_by_net.get(net) or []
        ns, nv, npd = len(segs), len(vias), len(pads)
        d = DSU(ns + nv + npd)
        S, V, P = lambda i: i, lambda i: ns + i, lambda i: ns + nv + i

        # segment endpoints on the same layer join
        for i in range(ns):
            for j in range(i + 1, ns):
                if segs[i]['L'] != segs[j]['L']:
                    continue
                if seg_seg_dist(segs[i]['a'], segs[i]['b'],
                                segs[j]['a'], segs[j]['b']) <= 0.5:
                    d.uni(S(i), S(j))
        # via <-> segment (via spans all layers)
        for vi, (vx, vy) in enumerate(vias):
            for si, s in enumerate(segs):
                if pt_seg_dist((vx, vy), s['a'], s['b']) <= tr + 0.5:
                    d.uni(V(vi), S(si))
            for vj in range(vi + 1, nv):
                if math.hypot(vx - vias[vj][0], vy - vias[vj][1]) <= 0.5:
                    d.uni(V(vi), V(vj))
        # pad <-> segment (pad must be on that layer)
        reach = []
        for pi, p in enumerate(pads):
            hit = False
            for si, s in enumerate(segs):
                if not pad_spans_layer(p, s['L']):
                    continue
                if seg_rect_dist(s['a'], s['b'], p) <= tr + 0.5:
                    d.uni(P(pi), S(si))
                    hit = True
            reach.append(hit)
        # pad <-> pad only if coincident (not expected)
        comp = defaultdict(list)
        for pi in range(npd):
            comp[d.find(P(pi))].append(pi)
        isolated = [pads[pi] for pi in range(npd) if not reach[pi]]
        conn[net] = {'pads': npd, 'segs': ns, 'vias': nv,
                     'pad_components': len(comp),
                     'isolated_pads': [{'des': p['des'], 'pin': p.get('padNumber'),
                                        'x': p['x'], 'y': p['y']} for p in isolated],
                     'all_connected': len(comp) <= 1 and npd > 0 and not isolated}

    # ---------------- 2) clearance plan vs existing ----------------
    ex_lines = [(ln['layer'], (ln['startX'], ln['startY']), (ln['endX'], ln['endY']),
                 (ln.get('net') or '').strip())
                for ln in (dump.get('copper') or {}).get('lines') or []
                if (ln.get('net') or '').strip() not in plan_nets]
    ex_vias = [((v['x'], v['y']), (v.get('net') or '').strip())
               for v in (dump.get('copper') or {}).get('vias') or []
               if (v.get('net') or '').strip() not in plan_nets]
    ex_pads = [(p, c.get('designator')) for c in dump.get('components') or []
               for p in c.get('pads') or []
               if (p.get('net') or '').strip() and (p.get('net') or '').strip() not in plan_nets]

    by_L = defaultdict(list)
    for L, a, b, n in ex_lines:
        by_L[L].append(('line', a, b, None, n))
    for pt, n in ex_vias:
        for L in (1, 2, 15, 16, 17, 18):
            by_L[L].append(('via', pt, None, vr, n))
    for p, des in ex_pads:
        lay = p.get('layer')
        for L in ((1, 2, 15, 16, 17, 18) if lay in (None, TH_LAYER) else (lay,)):
            by_L[L].append(('pad', None, None, p, (p.get('net') or '').strip(), des,
                            p.get('padNumber')))

    cats = Counter()
    per_net = Counter()
    per_net_other = Counter()
    samples = []
    worst = []

    for ent in plan:
        net = ent['net']
        for l in ent.get('lines') or []:
            L = LMAP.get(l['Layer'], l['Layer'])
            a = (float(l['X1']), float(l['Y1']))
            b = (float(l['X2']), float(l['Y2']))
            for item in by_L.get(L, []):
                kind = item[0]
                if kind == 'line':
                    _, c, e, _, onet = item
                    dd = seg_seg_dist(a, b, c, e)
                    gap = dd - tr - tr
                    need = CLR_TT
                    cat = 'plan-track vs existing-track'
                    onet_name = onet
                elif kind == 'via':
                    _, pt, _, r, onet = item
                    dd = pt_seg_dist(pt, a, b)
                    gap = dd - tr - r
                    need = CLR
                    cat = 'plan-track vs existing-via'
                    onet_name = onet
                else:
                    _, _, _, p, onet, des, pin = item
                    dd = seg_rect_dist(a, b, p)
                    gap = dd - tr
                    need = CLR
                    cat = 'plan-track vs existing-pad'
                    onet_name = onet
                if gap < need - 1e-6:
                    cats[cat] += 1
                    per_net[net] += 1
                    per_net_other[onet_name] += 1
                    rec = {'cat': cat, 'plan_net': net, 'other_net': onet_name,
                           'layer': L, 'gap_mil': round(gap, 2),
                           'deficit_mil': round(need - gap, 2), 'at': [round(a[0], 1), round(a[1], 1)]}
                    if len(samples) < 40:
                        samples.append(rec)
                    worst.append(rec)
        for v in ent.get('vias') or []:
            vp = (float(v[0]), float(v[1]))
            for L in (1, 2, 15, 16, 17, 18):
                for item in by_L.get(L, []):
                    kind = item[0]
                    if kind == 'line':
                        _, c, e, _, onet = item
                        dd = pt_seg_dist(vp, c, e)
                        gap = dd - vr - tr
                        need = CLR
                        cat = 'plan-via vs existing-track'
                    elif kind == 'via':
                        _, pt, _, r, onet = item
                        dd = math.hypot(vp[0] - pt[0], vp[1] - pt[1])
                        gap = dd - vr - r
                        need = CLR
                        cat = 'plan-via vs existing-via'
                    else:
                        _, _, _, p, onet, des, pin = item
                        dd = pt_rect_dist(vp, p)
                        gap = dd - vr
                        need = CLR
                        cat = 'plan-via vs existing-pad'
                    if gap < need - 1e-6:
                        cats[cat] += 1
                        per_net[net] += 1
                        per_net_other[onet] += 1
                        rec = {'cat': cat, 'plan_net': net, 'other_net': onet,
                               'layer': L, 'gap_mil': round(gap, 2),
                               'deficit_mil': round(need - gap, 2), 'at': [round(vp[0], 1), round(vp[1], 1)]}
                        if len(samples) < 40:
                            samples.append(rec)
                        worst.append(rec)

    # plan vs plan (different nets) — same-layer only
    pv_hits = Counter()
    for i, e1 in enumerate(plan):
        for e2 in plan[i + 1:]:
            for l1 in e1.get('lines') or []:
                L1 = LMAP.get(l1['Layer'], l1['Layer'])
                a = (float(l1['X1']), float(l1['Y1']))
                b = (float(l1['X2']), float(l1['Y2']))
                for l2 in e2.get('lines') or []:
                    if LMAP.get(l2['Layer'], l2['Layer']) != L1:
                        continue
                    c = (float(l2['X1']), float(l2['Y1']))
                    d2 = (float(l2['X2']), float(l2['Y2']))
                    dd = seg_seg_dist(a, b, c, d2)
                    gap = dd - tr - tr
                    if gap < CLR_TT - 1e-6:
                        pv_hits['plan-track vs plan-track'] += 1
                for v in e2.get('vias') or []:
                    vp = (float(v[0]), float(v[1]))
                    dd = pt_seg_dist(vp, a, b)
                    gap = dd - vr - tr
                    if gap < CLR - 1e-6:
                        pv_hits['plan-track vs plan-via'] += 1
            for v in e1.get('vias') or []:
                vp = (float(v[0]), float(v[1]))
                for l2 in e2.get('lines') or []:
                    a = (float(l2['X1']), float(l2['Y1']))
                    b = (float(l2['X2']), float(l2['Y2']))
                    dd = pt_seg_dist(vp, a, b)
                    gap = dd - vr - tr
                    if gap < CLR - 1e-6:
                        pv_hits['plan-track vs plan-via'] += 1
                for v2 in e2.get('vias') or []:
                    dd = math.hypot(vp[0] - float(v2[0]), vp[1] - float(v2[1]))
                    if dd - vr - vr < CLR - 1e-6:
                        pv_hits['plan-via vs plan-via'] += 1

    res = {
        'rules': {'clearance': CLR, 'clearanceTrackTrack': CLR_TT,
                  'trackWidth': TW, 'viaDiameter': VIA_D, 'trackR': tr, 'viaR': vr},
        'connectivity': conn,
        'nets_fully_connected': sum(1 for v in conn.values() if v['all_connected']),
        'nets_not_connected': sorted(n for n, v in conn.items() if not v['all_connected']),
        'clearance_vs_existing': {'total': sum(cats.values()), 'by_cat': dict(cats),
                                  'by_plan_net': per_net.most_common(),
                                  'by_other_net': per_net_other.most_common(),
                                  'samples': samples},
        'clearance_plan_vs_plan': dict(pv_hits),
    }
    json.dump(res, open(out_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('=== connectivity (plan copper joins all pads?) ===')
    print('fully connected: %d / %d' % (res['nets_fully_connected'], len(conn)))
    for n in res['nets_not_connected']:
        v = conn[n]
        print('  NOT CONNECTED %-40s pads=%d comps=%d isolated=%s' %
              (n, v['pads'], v['pad_components'],
               [(i['des'], i['pin']) for i in v['isolated_pads']][:6]))
    print()
    print('=== clearance plan vs EXISTING ===')
    print('total', sum(cats.values()), dict(cats))
    print('=== clearance plan vs PLAN ===')
    print(dict(pv_hits))
    print()
    print('top plan nets in violation:', per_net.most_common(10))
    print('top existing counterparties  :', per_net_other.most_common(10))
    for s2 in samples[:15]:
        print('  ', s2)


def pt_rect_dist(pt, p):
    c = pad_rect_corners(p)
    # point to rect distance
    x, y = pt
    minx, maxx = min(v[0] for v in c), max(v[0] for v in c)
    miny, maxy = min(v[1] for v in c), max(v[1] for v in c)
    dx = max(minx - x, 0, x - maxx)
    dy = max(miny - y, 0, y - maxy)
    return math.hypot(dx, dy)


if __name__ == '__main__':
    main()
