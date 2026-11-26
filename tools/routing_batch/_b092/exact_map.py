#!/usr/bin/env python3
"""Exact-clearance map around a point, 1 mil sampling (offline).

Shows which points a 10 mil track centre may occupy without violating
track-to-pad (5.98) or track-to-track (4.02) clearance vs existing copper.
"""
import json
import math
import sys

CLR_PAD = 5.98
CLR_TRACK = 5.98      # use the stricter of clearance / clearanceTrackTrack
TRACK_W = 10.0


def mmnorm(v):
    v = float(v)
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def dist_pad(px, py, pad):
    dx, dy = px - pad['x'], py - pad['y']
    if pad['rot']:
        a = math.radians(-pad['rot'])
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    w, h = pad['w'], pad['h']
    if pad['kind'] == 'RECT':
        qx = abs(lx) - w / 2.0
        qy = abs(ly) - h / 2.0
        if qx <= 0 and qy <= 0:
            return max(qx, qy)
        return math.hypot(max(qx, 0.0), max(qy, 0.0))
    if pad['kind'] in ('OVAL', 'ELLIPSE'):
        if w >= h:
            a = (w - h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - h / 2.0
        a = (h - w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - w / 2.0
    return math.hypot(lx, ly) - max(w, h) / 2.0


def seg_pt(x1, y1, x2, y2, px, py):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def main():
    board, px, py = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    radius = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0
    edge = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    dump = json.load(open(board, encoding='utf-8'))
    pads = []
    for c in dump['components']:
        for p in c.get('pads', []):
            sh = p.get('shape') or []
            if len(sh) < 3:
                continue
            pads.append(dict(des=c.get('designator'), pin=p.get('padNumber'),
                             net=(p.get('net') or '').strip(), x=p['x'], y=p['y'],
                             w=mmnorm(sh[1]), h=mmnorm(sh[2]), rot=float(p.get('rotation') or 0),
                             kind=sh[0], lay=p.get('layer')))
    lines = dump['copper']['lines']
    vias = dump['copper']['vias']
    # region
    print('region x %.0f..%.0f y %.0f..%.0f step %.1f' % (px - radius, px + radius, py - radius, py + radius, edge))
    n = int(2 * radius / edge) + 1
    rows = []
    occ = []
    for iy in range(n):
        y = py + radius - iy * edge
        row = []
        for ix in range(n):
            x = px - radius + ix * edge
            blk = False
            # pads
            for p in pads:
                half = max(p['w'], p['h']) / 2.0
                if abs(p['x'] - x) > half + 20 or abs(p['y'] - y) > half + 20:
                    continue
                if dist_pad(x, y, p) < TRACK_W / 2 + CLR_PAD:
                    blk = True
                    break
            if not blk:
                for l in lines:
                    half = TRACK_W / 2 + CLR_PAD
                    if abs(l['startX'] - x) > 60 + half or abs(l['endX'] - x) > 60 + half:
                        continue
                    if seg_pt(l['startX'], l['startY'], l['endX'], l['endY'], x, y) < TRACK_W / 2 + TRACK_W / 2 + CLR_TRACK:
                        blk = True
                        break
            if not blk:
                for v in vias:
                    if math.hypot(v['x'] - x, v['y'] - y) < 12 + TRACK_W / 2 + CLR_PAD:
                        blk = True
                        break
            row.append('#' if blk else '.')
        rows.append(row)
    # print every 2nd column for width
    step = max(1, int(round(2.0 / edge)))
    hdr = '      ' + ''.join(str(int(round((px - radius + ix * edge) / 100)) % 10) for ix in range(0, n, step * 10))
    print(hdr)
    for iy in range(0, n, step):
        print('%7.0f %s' % (py + radius - iy * edge, ''.join(rows[iy][ix] for ix in range(0, n, step))))


if __name__ == '__main__':
    main()
