#!/usr/bin/env python3
"""Independent offline collision precheck for a proposed routing plan.

Correctly uses pad width/height and via diameter, and compares against the
*current* copper dump (not the stale baseline). Reports geometry-only hits
between new plan copper and existing copper/pads of different nets. This is a
screen, not a substitute for authoritative EasyEDA DRC.
"""
import json, sys, math
from collections import defaultdict

PWR = {'GND', '+5V', '+VLED'}
LAYER_MAP = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
EPS = 1e-6


def segs_from_plan(plan, via_d=24.02):
    segs, vias = [], []
    for e in plan:
        net = e['net']
        w = float(e.get('width', 10))
        for l in e.get('lines', []):
            segs.append((net, LAYER_MAP.get(l['Layer'], l['Layer']),
                         float(l['X1']), float(l['Y1']), float(l['X2']), float(l['Y2']), w))
        for x, y in e.get('vias', []):
            vias.append((net, float(x), float(y), via_d, via_d/2))
    return segs, vias


def segs_from_dump(dump):
    segs, vias, pads = [], [], []
    c = dump.get('copper') or {}
    for l in c.get('lines') or []:
        segs.append((l.get('net'), l.get('layer'),
                     float(l['startX']), float(l['startY']),
                     float(l['endX']), float(l['endY']), float(l.get('lineWidth', 10))))
    for v in c.get('vias') or []:
        vias.append((v.get('net'), float(v['x']), float(v['y']),
                     float(v.get('diameter', 24)), float(v.get('holeDiameter', 12))))
    for comp in dump.get('components') or []:
        for p in comp.get('pads') or []:
            if not isinstance(p.get('x'), (int, float)):
                continue
            pads.append((p.get('net'), p.get('layer'), float(p['x']), float(p['y']),
                         float(p.get('width', 10)), float(p.get('height', 10)),
                         p.get('rotation', 0), p.get('shape')))
    return segs, vias, pads


def pt_seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx*dx + dy*dy
    if L2 < EPS:
        return math.hypot(px-x1, py-y1)
    t = max(0, min(1, ((px-x1)*dx + (py-y1)*dy)/L2))
    return math.hypot(px-(x1+t*dx), py-(y1+t*dy))


def seg_seg_dist(a, b):
    x1,y1,x2,y2 = a[:4]; u1,v1,u2,v2 = b[:4]
    # sample endpoints + projection onto the other segment
    ds = [pt_seg_dist(x1,y1,u1,v1,u2,v2), pt_seg_dist(x2,y2,u1,v1,u2,v2),
          pt_seg_dist(u1,v1,x1,y1,x2,y2), pt_seg_dist(u2,v2,x1,y1,x2,y2)]
    return min(ds)


def main():
    plan_p, dump_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
    plan = json.load(open(plan_p, encoding='utf-8'))
    dump = json.load(open(dump_p, encoding='utf-8'))
    rules = dump.get('rules') or {}
    via_d = float(rules.get('viaDiameterMil', 24.02))
    new_segs, new_vias = segs_from_plan(plan, via_d)
    old_segs, old_vias, pads = segs_from_dump(dump)
    rules = dump.get('rules') or {}
    clearance = float(rules.get('clearanceMil', 5.98))
    cl_tt = float(rules.get('clearanceTrackTrackMil', 4.02))
    hits = defaultdict(int)
    examples = defaultdict(list)

    def hit(kind, n1, n2, detail):
        if n1 == n2 or not n1 or not n2:
            return
        hits[kind] += 1
        if len(examples[kind]) < 8:
            examples[kind].append({'new_net': n1, 'old_net': n2, **detail})

    # new segment vs old segment (same layer)
    for ns in new_segs:
        for os_ in old_segs:
            if ns[1] != os_[1] or ns[0] == os_[0]:
                continue
            if seg_seg_dist(ns[2:6], os_[2:6]) < (ns[6]+os_[6])/2 + cl_tt:
                hit('track_track', ns[0], os_[0],
                    {'layers': [ns[1], os_[1]], 'dist': round(seg_seg_dist(ns[2:6], os_[2:6]), 3)})
    # new segment vs old pad
    for ns in new_segs:
        for pd in pads:
            if ns[0] == pd[0] or ns[1] != pd[1] or not pd[0]:
                continue
            d = pt_seg_dist(pd[2], pd[3], ns[2], ns[3], ns[4], ns[5])
            if d < (ns[6] + max(pd[4], pd[5]))/2 + clearance:
                hit('track_pad', ns[0], pd[0], {'pad': [pd[2], pd[3]], 'dist': round(d, 3)})
    # new via vs old copper/pads (via spans all layers)
    for nv in new_vias:
        for os_ in old_segs:
            if nv[0] == os_[0] or not os_[0]:
                continue
            d = pt_seg_dist(nv[1], nv[2], os_[2], os_[3], os_[4], os_[5])
            if d < nv[3]/2 + os_[6]/2 + clearance:
                hit('via_track', nv[0], os_[0], {'via': [nv[1], nv[2]], 'dist': round(d, 3)})
        for pd in pads:
            if nv[0] == pd[0] or not pd[0]:
                continue
            d = math.hypot(nv[1]-pd[2], nv[2]-pd[3])
            if d < nv[3]/2 + max(pd[4], pd[5])/2 + clearance:
                hit('via_pad', nv[0], pd[0], {'via': [nv[1], nv[2]], 'pad': [pd[2], pd[3]], 'dist': round(d, 3)})
        for ov in old_vias:
            if nv[0] == ov[0] or not ov[0]:
                continue
            d = math.hypot(nv[1]-ov[1], nv[2]-ov[2])
            if d < nv[3]/2 + ov[3]/2 + clearance:
                hit('via_via', nv[0], ov[0], {'via': [nv[1], nv[2]], 'other': [ov[1], ov[2]], 'dist': round(d, 3)})

    result = {'plan': plan_p, 'dump': dump_p,
              'new_segments': len(new_segs), 'new_vias': len(new_vias),
              'hits': dict(hits), 'examples': dict(examples),
              'note': 'geometry-only screen; EasyEDA DRC is authoritative'}
    json.dump(result, open(out_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: result[k] for k in ('new_segments','new_vias','hits')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
