#!/usr/bin/env python3
"""Validated pad clearance model for easyeda dump (B04-2 PCB107).

Rules derived from the dump + DRC calibration:
  * pad['width']  = world X extent, pad['height'] = world Y extent
  * a dimension value v with 0 < v < 5 is in MM -> v*39.3701 mil (mixed-unit dump)
  * shape[0]=='RECT'  -> axis-aligned rectangle
    shape[0] in ELLIPSE/OVAL -> stadium: rect of (w - min, h - min) inflated by min/2
Used as a conservative (never over-estimating) clearance oracle.
"""
import json, math

def mil(v):
    v = float(v)
    return v * 39.3701 if 0 < v < 5.0 else v

def geom(p):
    w = mil(p['width']); h = mil(p['height'])
    typ = (p.get('shape') or ['RECT'])[0]
    if typ == 'RECT':
        return ('rect', p['x'], p['y'], w, h)
    m = min(w, h)
    return ('stad', p['x'], p['y'], max(0.0, w - m), max(0.0, h - m), m / 2.0)

def seg_seg(ax, ay, bx, by, cx, cy, dx, dy):
    def pt_seg(px, py, x1, y1, x2, y2):
        vx, vy = x2-x1, y2-y1; wx, wy = px-x1, py-y1
        L2 = vx*vx + vy*vy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, (wx*vx + wy*vy)/L2))
        return math.hypot(px-(x1+vx*t), py-(y1+vy*t))
    def ccw(x1,y1,x2,y2,x3,y3):
        return (y3-y1)*(x2-x1) > (y2-y1)*(x3-x1)
    if (ccw(ax,ay,cx,cy,dx,dy) != ccw(bx,by,cx,cy,dx,dy) and
        ccw(ax,ay,bx,by,cx,cy) != ccw(ax,ay,bx,by,dx,dy)):
        return 0.0
    return min(pt_seg(ax,ay,cx,cy,dx,dy), pt_seg(bx,by,cx,cy,dx,dy),
               pt_seg(cx,cy,ax,ay,bx,by), pt_seg(dx,dy,ax,ay,bx,by))

def gap_mil(p, q):
    a = geom(p); b = geom(q)
    if a[0] == 'rect' and b[0] == 'rect':
        gx = max(0.0, abs(a[1]-b[1]) - (a[3]+b[3])/2.0)
        gy = max(0.0, abs(a[2]-b[2]) - (a[4]+b[4])/2.0)
        return math.hypot(gx, gy) if (gx and gy) else gx + gy
    if a[0] == 'rect' or b[0] == 'rect':
        r, s = (a, b) if a[0] == 'rect' else (b, a)
        _, cx, cy, sx, sy, rad = s
        px = min(max(cx, r[1]-r[3]/2.0), r[1]+r[3]/2.0)
        py = min(max(cy, r[2]-r[4]/2.0), r[2]+r[4]/2.0)
        return max(0.0, math.hypot(cx-px, cy-py) - rad)
    _, ax, ay, alx, aly, ar = a
    _, bx, by, blx, bly, br = b
    d = seg_seg(ax-alx/2, ay-aly/2, ax+alx/2, ay+aly/2,
                bx-blx/2, by-bly/2, bx+blx/2, by+bly/2)
    return max(0.0, d - (ar + br))

def load(dump):
    out = {}
    for c in dump['components']:
        for p in (c.get('pads') or []):
            out[p['primitiveId']] = (c['designator'], c, p)
    return out

if __name__ == '__main__':
    import sys
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    rows = json.load(open(sys.argv[2], encoding='utf-8'))
    pads = load(dump)
    ok = bad = 0; diffs = []
    for r in rows:
        ids = r['objs']
        if ids[0] not in pads or ids[1] not in pads: continue
        g = gap_mil(pads[ids[0]][2], pads[ids[1]][2]) * 0.0254
        if abs(g - r['dist']) < 0.0025: ok += 1
        else:
            bad += 1
            diffs.append((round(g,4), round(r['dist'],4), r['d1'],r['p1'],r['d2'],r['p2']))
    print('PMODEL validation vs DRC: ok=%d bad=%d' % (ok, bad))
    for d in diffs[:12]: print('  model=%.4f drc=%.4f  %s.%s / %s.%s' % d)
