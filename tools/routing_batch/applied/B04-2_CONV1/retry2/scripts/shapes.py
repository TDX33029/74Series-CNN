#!/usr/bin/env python3
"""Exact pad shapes from easyeda dump, validated vs DRC clearance rows.

shape = [TYPE, a, b, (corner)] where a is MM (if <5) else mil, b is mil.
Local extents (a_mil, b_mil); pad['rotation'] rotates local axes (0/90/180).
Types: ELLIPSE/OVAL -> ellipse (a==b -> circle); RECT -> rectangle.
"""
import json, math

MIL2MM = 0.0254

def dims(p):
    sh = p.get('shape') or []
    if len(sh) >= 3:
        a = float(sh[1]); b = float(sh[2])
        if 0 < a < 5.0: a *= 39.3701
        return sh[0], a, b
    return 'RECT', float(p.get('width') or 0), float(p.get('height') or 0)

def shape_of(p):
    typ, a, b = dims(p)
    rot = float(p.get('rotation') or 0) % 180
    if abs(rot - 90) < 45:      # rotate local axes 90deg
        ex, ey = b, a
    else:
        ex, ey = a, b
    return typ, p['x'], p['y'], ex, ey, a, b

def dist(pa, pb):
    """minimum copper distance in mil between two pads (0 if touching/overlap)"""
    ta, xa, ya, exa, eya, aa, ba = shape_of(pa)
    tb, xb, yb, exb, eyb, ab, bb = shape_of(pb)
    dx = abs(xa-xb); dy = abs(ya-yb)
    if ta == 'RECT' and tb == 'RECT':
        def gp(l1, d, l2): return max(0.0, d - (l1+l2)/2.0)
        gx = gp(exa, dx, exb); gy = gp(eya, dy, eyb)
        return math.hypot(gx, gy) if gx and gy else gx + gy
    if ta != 'RECT' and tb != 'RECT':
        # ellipse vs ellipse: conservative inscribed circle model unless both circles
        if abs(aa-ba) < 0.01 and abs(ab-bb) < 0.01:
            return max(0.0, math.hypot(dx, dy) - (aa+ab)/2.0)
        # treat as circle of the minor diameter (conservative lower bound)
        return max(0.0, math.hypot(dx, dy) - (min(aa,ba)+min(ab,bb))/2.0)
    # rect vs ellipse
    if ta == 'RECT':
        rx, ry, rex, rey = xa, ya, exa, eya
        cx, cy, cd = xb, yb, min(ab, bb)
    else:
        rx, ry, rex, rey = xb, yb, exb, eyb
        cx, cy, cd = xa, ya, min(aa, ba)
    px = min(max(cx, rx-rex/2), rx+rex/2)
    py = min(max(cy, ry-rey/2), ry+rey/2)
    return max(0.0, math.hypot(cx-px, cy-py) - cd/2.0)

if __name__ == '__main__':
    import sys
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    rows = json.load(open(sys.argv[2], encoding='utf-8'))
    pads = {}
    for c in dump['components']:
        for p in (c.get('pads') or []):
            pads[p['primitiveId']] = (c['designator'], p)
    ok = bad = 0; diffs = []
    rect_pads = 0
    for c in dump['components']:
        for p in (c.get('pads') or []):
            if dims(p)[0] == 'RECT': rect_pads += 1
    for r in rows:
        ids = r['objs']
        if ids[0] not in pads or ids[1] not in pads: continue
        g = dist(pads[ids[0]][1], pads[ids[1]][1]) * MIL2MM
        if abs(g - r['dist']) < 0.0035: ok += 1
        else:
            bad += 1
            diffs.append((round(g,4), round(r['dist'],4), r['d1'],r['p1'],r['d2'],r['p2']))
    print('shape model: ok=%d bad=%d | RECT pads on board: %d' % (ok, bad, rect_pads))
    for d in diffs[:14]: print('  model=%.4f drc=%.4f  %s.%s / %s.%s' % d)
