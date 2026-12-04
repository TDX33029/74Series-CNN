#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exact 2-D distances for the power-fanout legality checks (mil).

The first fanout version sampled segments and only used the four rectangle
edges, which let six +VLED stubs run over neighbouring resistor pads and five
vias sit 3-5 mil from signal tracks (DRC found 11 clearance errors).  These
helpers are exact: point/segment to rectangle and segment to segment.
"""
import math


def point_rect(px, py, r):
    dx = max(r[0] - px, 0.0, px - r[2])
    dy = max(r[1] - py, 0.0, py - r[3])
    return math.hypot(dx, dy)


def point_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_rect(x1, y1, x2, y2, r):
    """Distance between a segment and an axis-aligned rectangle (0 if crossing)."""
    # inside?
    if (r[0] <= x1 <= r[2] and r[1] <= y1 <= r[3]) or \
       (r[0] <= x2 <= r[2] and r[1] <= y2 <= r[3]):
        return 0.0
    best = 1e18
    edges = ((r[0], r[1], r[2], r[1]), (r[2], r[1], r[2], r[3]),
             (r[2], r[3], r[0], r[3]), (r[0], r[3], r[0], r[1]))
    for a, b, c, d in edges:
        best = min(best, seg_seg(x1, y1, x2, y2, a, b, c, d))
    # a segment may pass on either side without touching an edge endpoint
    if best > 0:
        for px, py in ((x1, y1), (x2, y2)):
            best = min(best, point_rect(px, py, r))
    return best


def _orient(ax, ay, bx, by, cx, cy):
    v = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    return 0.0 if abs(v) < 1e-12 else (1.0 if v > 0 else -1.0)


def seg_seg(x1, y1, x2, y2, x3, y3, x4, y4):
    """Exact segment-to-segment distance (0 when they cross)."""
    o1 = _orient(x1, y1, x2, y2, x3, y3)
    o2 = _orient(x1, y1, x2, y2, x4, y4)
    o3 = _orient(x3, y3, x4, y4, x1, y1)
    o4 = _orient(x3, y3, x4, y4, x2, y2)
    if o1 != o2 and o3 != o4:
        return 0.0
    best = min(point_seg(x3, y3, x1, y1, x2, y2), point_seg(x4, y4, x1, y1, x2, y2),
               point_seg(x1, y1, x3, y3, x4, y4), point_seg(x2, y2, x3, y3, x4, y4))
    return best


def point_poly(px, py, rings):
    """Even-odd containment over a list of rings (flat [x,y,...] or [x,y,'L'|ARC,...])."""
    inside = False
    for ring in rings:
        pts = []
        i, n = 0, len(ring)
        while i < n:
            x, y = ring[i], ring[i + 1]
            pts.append((x, y))
            i += 2
            while i < n and isinstance(ring[i], str):
                i += 1
        for k in range(len(pts)):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % len(pts)]
            if (y1 > py) != (y2 > py):
                xin = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                if px < xin:
                    inside = not inside
    return inside
