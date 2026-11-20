# -*- coding: utf-8 -*-
"""Analyze B06-3 board data package: outline, comps, pads, footprints, nets."""
import json, sys, math
from collections import Counter, defaultdict

bd = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json", encoding="utf-8"))

outline = bd["outline"][0]["poly"]
rx, ry, rw, rh = outline[1], outline[2], outline[3], outline[4]
print("outline poly:", outline)
print(f"board x[{rx},{rx+rw}] y[{ry-rh},{ry}]")

comps = bd["comps"]
print("total comps:", len(comps))
print("total pins:", sum(len(c["pins"]) for c in comps))

pref = Counter()
for c in comps:
    p = "".join(ch for ch in c["des"] if ch.isalpha())
    pref[p] += 1
print("prefix counts:", dict(pref))

# footprint types for non-J
fps = Counter()
for c in comps:
    if not c["des"].startswith("J"):
        fps[c["fp"]] += 1
print("\nnon-J footprints:")
for f, n in fps.most_common():
    print(f"  {n:3d}  {f}")

# layer distribution
lay = Counter((c["layer"], c["rot"]) for c in comps if not c["des"].startswith("J"))
print("\nnon-J (layer,rot) counts:", dict(lay))

# LED designators
leds = sorted(c["des"] for c in comps if c["des"].startswith("LED"))
print("\nLEDs:", len(leds))
print(leds)

# current positions summary (are they outside board?)
xs = [c["x"] for c in comps if not c["des"].startswith("J")]
ys = [c["y"] for c in comps if not c["des"].startswith("J")]
print(f"\nnon-J origin x[{min(xs)},{max(xs)}] y[{min(ys)},{max(ys)}]")
