#!/usr/bin/env python3
"""Offline analysis of the DeepSeek plan against the live board.

1) Per-net geometric connectivity of the PLAN itself: are all pads of a target
   net actually joined by the plan's tracks/vias?
2) Clearance audit with CORRECT via/pad radii (the first pre-flight used a wrong
   via requirement and therefore missed via conflicts).

Usage:
  python -I tools/routing_batch/_audit_b09_2_deepseek.py <before_dump.json> <plan.json> <out.json>
"""
import json
import math
import sys
from collections import defaultdict

EPS = 1e-9
LMAP = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}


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


def rect_seg_dist(p1, p2, cx, cy, w, h):
    """Distance from segment to axis-aligned pad rect (conservative: rect, not oval)."""
    # sample the rect boundary densely is overkill; use point-to-rect distance at
    # closest segment point via iterative refinement
    hw, hh = w / 2.0, h / 2.0
    # candidate: distance from rect center minus nothing; instead clamp approach:
    # minimize over segment parameter of distance(point, rect)
    def d_pt(px, py):
        dx = max(abs(px - cx) - hw, 0.0)
        dy = max(abs(py - cy) - hh, 0.0)
        return math.hypot(dx, dy)
    x1, y1 = p1
    x2, y2 = p2
    lo, hi = 0.0, 1.0
    best = min(d_pt(x1, y1), d_pt(x2, y2))
    for _ in range(40):  # ternary search on convex distance function
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        d1 = d_pt(x1 + m1 * (x2 - x1), y1 + m1 * (y2 - y1))
        d2 = d_pt(x1 + m2 * (x2 - x1), y1 + m2 * (y2 - y1))
        best = min(best, d1, d2)
        if d1 < d2:
            hi = m2
        else:
            lo = m1
    return max(best, 0.0)


def union_find(n):
    p = list(range(n))

    def find(a):
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def uni(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            p[rb] = ra
    return find, uni


def main():
    dump_p, plan_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(dump_p, encoding='utf-8'))
    plan = json.load(open(plan_p, encoding='utf-8'))
    rules = dump.get('rules') or {}
    clr = float(rules.get('clearanceMil') or 5.98)
    clr_tt = float(rules.get('clearanceTrackTrackMil') or 4.02)
    via_d = float(rules.get('viaDiameterMil') or 24.02)
    tw = float(rules.get('trackWidthMil') or 10)

    plan_by_net = {e['net']: e for e in plan}
    plan_nets = set(plan_by_net)

    # pads per target net (layer-aware; TH pads span all layers)
    pads_by_net = defaultdict(list)
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            net = (p.get('net') or '').strip()
            if net in plan_nets:
                pads_by_net[net].append({
                    'x': p['x'], 'y': p['y'], 'w': p.get('w') or 0,
                    'h': p.get('h') or 0, 'layer': p.get('layer'),
                    'th': bool(p.get('th') or p.get('through')),
                    'des': c.get('designator'), 'num': p.get('num')})

    # ---------- 1) plan connectivity ----------
    conn = {}
    for net in sorted(plan_nets):
        ent = plan_by_net[net]
        segs = [{'L': LMAP.get(l['Layer'], l['Layer']),
                 'a': (float(l['X1']), float(l['Y1'])),
                 'b': (float(l['X2']), float(l['Y2']))}
                for l in ent.get('lines') or []]
        vias = [(float(v[0]), float(v[1])) for v in ent.get('vias') or []]
        pads = pads_by_net.get(net) or []
        n_s, n_v, n_p = len(segs), len(vias), len(pads)
        find, uni = union_find(n_s + n_v + n_p)
        seg_i = lambda i: i
        via_i = lambda i: n_s + i
        pad_i = lambda i: n_s + n_v + i

        # vias join every layer they pass through, so union via with any seg
        # whose endpoint/segment passes the via point
        for vi, (vx, vy) in enumerate(vias):
            for si, s in enumerate(segs):
                if seg_point_dist(s['a'], s['b'], (vx, vy)) <= tw / 2.0 + 1e-6:
                    uni(via_i(vi), seg_i(si))
        # also vias connect to each other if coincident
        for i in range(n_v):
            for j in range(i + 1, n_v):
                if math.hypot(vias[i][0] - vias[j][0], vias[i][1] - vias[j][1]) <= 1e-6:
                    uni(via_i(i), via_i(j))
        # pads join segments on their layer (TH pads on any layer)
        for pi, p in enumerate(pads):
            rad = max(p['w'] or 0, p['h'] or 0) / 2.0
            for si, s in enumerate(segs):
                if not p['th'] and p['layer'] is not None and s['L'] != p['layer']:
                    continue
                dd = rect_seg_dist(s['a'], s['b'], p['x'], p['y'],
                                   p['w'] or 0, p['h'] or 0) if (p['w'] or p['h']) else \
                    seg_point_dist(s['a'], s['b'], (p['x'], p['y']))
                need = tw / 2.0 + 0.5  # track must reach into/onto the pad
                if dd <= need:
                    uni(pad_i(pi), seg_i(si))
        # component sizes over pads only
        comp = defaultdict(list)
        for pi, p in enumerate(pads):
            comp[find(pad_i(pi))].append(pi)
        ncomp = len(comp)
        worst = max((len(v) for v in comp.values()), default=0)
        conn[net] = {'pads': n_p, 'segs': n_s, 'vias': n_v,
                     'pad_components': ncomp,
                     'largest_component_pads': worst,
                     'all_connected': ncomp <= 1,
                     'layers': sorted({s['L'] for s in segs})}

    # ---------- 2) clearance audit, correct radii ----------
    ex_lines = []
    for ln in (dump.get('copper') or {}).get('lines') or []:
        net = (ln.get('net') or '').strip()
        if net and net not in plan_nets:
            ex_lines.append((ln.get('layer'), (ln['startX'], ln['startY']),
                             (ln['endX'], ln['endY']), net))
    ex_vias = [(v.get('layer'), (v['x'], v['y']), (v.get('net') or '').strip())
               for v in (dump.get('copper') or {}).get('vias') or []
               if (v.get('net') or '').strip() and (v.get('net') or '').strip() not in plan_nets]
    ex_pads = []
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            net = (p.get('net') or '').strip()
            if net and net not in plan_nets:
                ex_pads.append((p.get('layer'), (p['x'], p['y']), p.get('w') or 0,
                                p.get('h') or 0, net, c.get('designator'), p.get('num')))

    by_L_lines = defaultdict(list)
    for L, a, b, n in ex_lines:
        by_L_lines[L].append((a, b, n))
    by_L_vias = defaultdict(list)
    for L, pt, n in ex_vias:
        by_L_vias[L].append((pt, n))
    by_L_pads = defaultdict(list)
    for L, pt, w, h, n, des, num in ex_pads:
        by_L_pads[L].append((pt, max(w, h) / 2.0, n, des, num))

    hits = {'track-track': 0, 'track-via': 0, 'track-pad': 0, 'via-pad': 0,
            'via-track': 0, 'via-via': 0}
    samples = []

    track_r = tw / 2.0
    via_r = via_d / 2.0
    for ent in plan:
        net = ent['net']
        for l in ent.get('lines') or []:
            L = LMAP.get(l['Layer'], l['Layer'])
            a = (float(l['X1']), float(l['Y1']))
            b = (float(l['X2']), float(l['Y2']))
            for c, d, onet in by_L_lines.get(L, []):
                dd = min(seg_point_dist(a, b, c), seg_point_dist(a, b, d),
                         seg_point_dist(c, d, a), seg_point_dist(c, d, b))
                need = clr_tt + track_r + track_r
                if dd < need - 1e-6:
                    hits['track-track'] += 1
                    if len(samples) < 40:
                        samples.append({'kind': 'track-track', 'net': net, 'other': onet,
                                        'layer': L, 'gap_mil': round(dd - track_r * 2, 3),
                                        'need_mil': round(clr_tt, 3)})
            for pt, onet in by_L_vias.get(L, []):
                need = clr + via_r + track_r
                dd = seg_point_dist(a, b, pt)
                if dd < need - 1e-6:
                    hits['track-via'] += 1
                    if len(samples) < 40:
                        samples.append({'kind': 'track-via', 'net': net, 'other': onet,
                                        'layer': L, 'gap_mil': round(dd - via_r - track_r, 3),
                                        'need_mil': round(clr, 3)})
            for pt, r, onet, des, num in by_L_pads.get(L, []):
                need = clr + r + track_r
                dd = seg_point_dist(a, b, pt)
                if dd < need - 1e-6:
                    hits['track-pad'] += 1
                    if len(samples) < 40:
                        samples.append({'kind': 'track-pad', 'net': net, 'other': onet,
                                        'otherdes': des, 'otherpin': num, 'layer': L,
                                        'gap_mil': round(dd - r - track_r, 3),
                                        'need_mil': round(clr, 3)})
        for v in ent.get('vias') or []:
            vp = (float(v[0]), float(v[1]))
            for L in (1, 15):
                for c, d, onet in by_L_lines.get(L, []):
                    need = clr + via_r + track_r
                    dd = seg_point_dist(c, d, vp)
                    if dd < need - 1e-6:
                        hits['via-track'] += 1
            for pt, r, onet, des, num in by_L_pads.get(L, []):
                need = clr + via_r + r
                dd = math.hypot(vp[0] - pt[0], vp[1] - pt[1])
                if dd < need - 1e-6:
                    hits['via-pad'] += 1
                    if len(samples) < 40:
                        samples.append({'kind': 'via-pad', 'net': net, 'other': onet,
                                        'otherdes': des, 'otherpin': num, 'layer': L,
                                        'gap_mil': round(dd - via_r - r, 3),
                                        'need_mil': round(clr, 3)})

    res = {'connectivity': conn,
           'nets_fully_connected': sum(1 for v in conn.values() if v['all_connected']),
           'nets_partial': sorted(n for n, v in conn.items() if not v['all_connected']),
           'clearance': {'hits': hits, 'total': sum(hits.values()), 'samples': samples,
                         'radii': {'track': track_r, 'via': via_r},
                         'need': {'track-track': clr_tt, 'track-via': clr,
                                  'track-pad': clr}}}
    json.dump(res, open(out_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('=== plan connectivity (pads joined by plan copper) ===')
    print('nets fully connected: %d / %d' % (res['nets_fully_connected'], len(conn)))
    for n in res['nets_partial']:
        v = conn[n]
        print('  PARTIAL %-40s pads=%d comps=%d largest=%d' %
              (n, v['pads'], v['pad_components'], v['largest_component_pads']))
    print()
    print('=== clearance audit with correct radii ===')
    print('hits:', hits, 'total', sum(hits.values()))
    for s in samples[:15]:
        print('  ', s)


if __name__ == '__main__':
    main()
