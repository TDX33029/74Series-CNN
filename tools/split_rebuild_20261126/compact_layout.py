"""Compact a net-label layout into the target A4 schematic sheet.

layout-plan --net-labels packs components into wide columns (up to 2380 raw)
that overflow A4 (1170x825 here).  This script rigidly translates each
component island (placement + its pin-anchored flags) onto a tight grid inside
A4, and scales the wire lead segments to follow their anchored pins.  Net
names, pin numbers, ownership and relative geometry stay unchanged.

Run: python -I compact_layout.py <composition.json> <out.json>
"""
import json
import sys

PATH, OUT = sys.argv[1], sys.argv[2]
SHEET = {"minX": 0, "minY": 0, "maxX": 1170, "maxY": 825}
MARGIN_X, TOP_Y = 12, 800
CELL_W, CELL_H, COLS = 90, 45, 12

d = json.load(open(PATH, encoding="utf-8"))
d["sheet"] = dict(SHEET)
d.pop("paperless", None)
geom = next(m for m in d["modules"] if m.get("placements"))
placements = geom["placements"]
flags = geom.get("flags", [])
wires = geom.get("wires", [])

# componentId -> placement old x/y
old = {p.get("primitiveId") or p.get("designator"): (p["x"], p["y"])
       for p in placements}
order = sorted(placements, key=lambda p: p.get("designator", ""))
delta = {}
for i, p in enumerate(order):
    key = p.get("primitiveId") or p.get("designator")
    nx = MARGIN_X + (i % COLS) * CELL_W
    ny = TOP_Y - (i // COLS) * CELL_H
    delta[key] = (nx - p["x"], ny - p["y"])


def shift_pt(o, dx, dy):
    for k, isx in (("x", 1), ("y", 0), ("pinX", 1), ("pinY", 0),
                   ("X1", 1), ("Y1", 0), ("X2", 1), ("Y2", 0)):
        if k in o and isinstance(o[k], (int, float)):
            o[k] += dx if isx else dy
    b = o.get("bbox")
    if isinstance(b, dict):
        for k in ("minX", "maxX"):
            if k in b: b[k] += dx
        for k in ("minY", "maxY"):
            if k in b: b[k] += dy
    for p in o.get("pins", []) or []:
        shift_pt(p, dx, dy)


for p in placements:
    key = p.get("primitiveId") or p.get("designator")
    dx, dy = delta.get(key, (0, 0))
    shift_pt(p, dx, dy)

for f in flags:
    cid = (f.get("anchor") or {}).get("componentId")
    dx, dy = delta.get(cid, (0, 0))
    shift_pt(f, dx, dy)

# wires: translate by the delta of the closest placement to their first point
for w in wires:
    pts = w.get("points") or []
    if not pts or not isinstance(pts[0], list):
        continue
    px, py = pts[0][0], pts[0][1]
    best, bd = None, None
    for p in placements:
        dist = abs(p["x"] - px) + abs(p["y"] - py)
        if bd is None or dist < bd:
            bd, best = dist, p
    if best is None:
        continue
    key = best.get("primitiveId") or best.get("designator")
    dx, dy = delta.get(key, (0, 0))
    for pt in pts:
        if len(pt) >= 2:
            pt[0] += dx
            pt[1] += dy

xs = [p["x"] for p in placements]
ys = [p["y"] for p in placements]
print("placements x", min(xs), max(xs), "y", min(ys), max(ys))
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", OUT)
