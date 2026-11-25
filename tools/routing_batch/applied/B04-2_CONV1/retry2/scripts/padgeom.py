#!/usr/bin/env python3
"""Pad geometry model for easyeda dump (B04-2).
Discovery: pad['shape'] = [TYPE, d1, d2] where d1 is in MM and d2 in MIL.
Pad is a stadium: long axis = larger of (d1*39.3701, d2), radius = smaller/2.
pad['rotation'] rotates the local (d1,d2) axes; but since we take max/min it is
orientation-symmetric, and the long axis ends up along X if width>=height else Y.
Validation target: DRC reported pad-pad distance (mm).
"""
import json, math

MIL_MM = 0.0254

def pad_axes(p):
    """return (cx, cy, half_long, radius, long_axis) with all values in mil"""
    sh = p.get('shape') or []
    if len(sh) >= 3:
        d1 = float(sh[1]); d2 = float(sh[2])
        a = d1 * 39.3701 if d1 < 5.0 else d1   # mm-ish -> mil
        b = d2
    else:
        a = float(p.get('width') or 0); b = float(p.get('height') or 0)
    # world orientation: use width/height if they carry orientation
    w = float(p.get('width') or 0); h = float(p.get('height') or 0)
    ww = w * 39.3701 if 0 < w < 5.0 else w
    hh = h * 39.3701 if 0 < h < 5.0 else h
    if ww > 0 and hh > 0:
        a, b = ww, hh
    L = max(a, b); R = min(a, b)
    return p['x'], p['y'], L/2.0, R/2.0, ('x' if a >= b else 'y')

def core_segment(p):
    cx, cy, hl, r, axis = pad_axes(p)
    half = max(0.0, hl - r)
    if axis == 'x':
        return (cx-half, cy), (cx+half, cy), r
    return (cx, cy-half), (cx, cy+half), r

def seg_seg_dist(p1, q1, p2, q2):
    def dot(a, b): return a[0]*b[0] + a[1]*b[1]
    def sub(a, b): return (a[0]-b[0], a[1]-b[1])
    def pt_seg(p, a, b):
        ab = sub(b, a); ap = sub(p, a)
        L2 = dot(ab, ab)
        if L2 == 0: return math.hypot(ap[0], ap[1])
        t = max(0.0, min(1.0, dot(ap, ab)/L2))
        proj = (a[0]+ab[0]*t, a[1]+ab[1]*t)
        return math.hypot(p[0]-proj[0], p[1]-proj[1])
    # quick intersect check
    def ccw(A, B, C): return (C[1]-A[1])*(B[0]-A[0]) > (B[1]-A[1])*(C[0]-A[0])
    if (ccw(p1, p2, q2) != ccw(q1, p2, q2)) and (ccw(p1, q1, p2) != ccw(p1, q1, q2)):
        return 0.0
    return min(pt_seg(p1, p2, q2), pt_seg(q1, p2, q2),
               pt_seg(p2, p1, q1), pt_seg(q2, p1, q1))

def pad_gap_mil(p1, p2):
    a1, b1, r1 = core_segment(p1)
    a2, b2, r2 = core_segment(p2)
    return seg_seg_dist(a1, b1, a2, b2) - (r1 + r2)

def load_pads(dump):
    pads = {}
    for c in dump['components']:
        for p in (c.get('pads') or []):
            pads[p['primitiveId']] = (c['designator'], p)
    return pads

if __name__ == '__main__':
    import sys
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    rows = json.load(open(sys.argv[2], encoding='utf-8'))
    pads = load_pads(dump)
    ok = bad = 0; diffs = []
    for r in rows:
        ids = r['objs']
        if ids[0] not in pads or ids[1] not in pads: continue
        g = pad_gap_mil(pads[ids[0]][1], pads[ids[1]][1]) * MIL_MM
        if abs(g - r['dist']) < 0.004: ok += 1
        else:
            bad += 1
            diffs.append((round(g,4), round(r['dist'],4), r['d1'], r['p1'], r['d2'], r['p2']))
    print('stadium model: ok=%d bad=%d' % (ok, bad))
    for d in diffs[:12]:
        print('  model=%.4f drc=%.4f  %s.%s / %s.%s' % d)
