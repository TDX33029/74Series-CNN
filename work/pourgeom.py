#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read `pcb poured-list` output as copper polygons (mil, y-up).

A via only joins a plane if it lands inside that plane's *main* copper body; a
via in a pour void is dead copper and leaves the pad unconnected (B10A-4 kept
8 pads unconnected after 56 stubs for exactly this reason).  These helpers turn
the poured geometry into queryable fills so the fanout can pick a site that is
certainly inside the plane.

Ring encoding from the CLI: [x, y, 'L', x, y, 'ARC', sweep, x, y, ...] - a
command follows the point it applies to; arcs are approximated by their chord
(conservative: the chord lies inside the true copper for outward bulges).
"""
import json, math


def parse_ring(tok):
    pts, i, n = [], 0, len(tok)
    while i < n:
        t = tok[i]
        if isinstance(t, str):
            i += 2 if t == 'ARC' else 1
            continue
        if i + 1 >= n:
            break
        pts.append((float(t), float(tok[i + 1])))
        i += 2
    return pts


def _area(pts):
    a = 0.0
    for k in range(len(pts)):
        x1, y1 = pts[k]
        x2, y2 = pts[(k + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0


def load(path):
    """{(net, layerId): [fill]} with fill = {rings, bbox, area}"""
    d = json.load(open(path, encoding='utf-8'))
    out = {}
    for p in (d.get('result') or {}).get('poured') or []:
        key = (p.get('net'), p.get('layer'))
        for f in p.get('fills') or []:
            rings = [parse_ring(r) for r in f.get('source') or []]
            rings = [r for r in rings if len(r) >= 3]
            if not rings:
                continue
            xs = [x for r in rings for x, _ in r]
            ys = [y for r in rings for _, y in r]
            out.setdefault(key, []).append(
                dict(rings=rings, bbox=(min(xs), min(ys), max(xs), max(ys)),
                     area=sum(_area(r) for r in rings)))
    return out


def contains(fill, x, y):
    b = fill['bbox']
    if not (b[0] <= x <= b[2] and b[1] <= y <= b[3]):
        return False
    inside = False
    for ring in fill['rings']:
        n = len(ring)
        for k in range(n):
            x1, y1 = ring[k]
            x2, y2 = ring[(k + 1) % n]
            if (y1 > y) != (y2 > y):
                xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x < xin:
                    inside = not inside
    return inside


def interior(fills, x, y, margin=20.0, samples=8):
    """True when a disc of radius `margin` around (x,y) is inside one fill."""
    for f in fills:
        if not contains(f, x, y):
            continue
        ok = True
        for k in range(samples):
            a = 2 * math.pi * k / samples
            if not contains(f, x + margin * math.cos(a), y + margin * math.sin(a)):
                ok = False
                break
        if ok:
            return True
    return False
