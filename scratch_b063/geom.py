# -*- coding: utf-8 -*-
"""Measure exact pad geometry per footprint; J header extent; LED pad offsets."""
import json
from collections import defaultdict

bd = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json", encoding="utf-8"))
comps = bd["comps"]

# group non-J comps by fp, measure pad bbox relative to origin (rot=0 baseline)
g = defaultdict(list)
for c in comps:
    if c["des"].startswith("J"):
        continue
    g[c["fp"]].append(c)

print("=== per footprint: pad rel bbox (rot=0), sample comps ===")
for fp, cs in sorted(g.items()):
    x0 = y0 = 1e9; x1 = y1 = -1e9
    # per-pin relative offsets from first comp
    c0 = cs[0]
    rel = [(round(p["x"] - c0["x"], 1), round(p["y"] - c0["y"], 1), p["pad"], p["n"]) for p in c0["pins"]]
    for c in cs:
        for p in c["pins"]:
            dx, dy = p["x"] - c["x"], p["y"] - c["y"]
            x0 = min(x0, dx); x1 = max(x1, dx); y0 = min(y0, dy); y1 = max(y1, dy)
    print(f"\n{fp}  n={len(cs)}")
    print(f"  pad bbox rel origin: x[{x0:.1f},{x1:.1f}] y[{y0:.1f},{y1:.1f}]  (span {x1-x0:.1f} x {y1-y0:.1f})")
    if len(cs) <= 3 or "LED" in fp or "R0402" in fp or "SOT" in fp:
        for r in sorted(rel):
            print("   pin", r)

# J header
j = [c for c in comps if c["des"].startswith("J")][0]
xs = [p["x"] for p in j["pins"]]; ys = [p["y"] for p in j["pins"]]
print(f"\n=== J {j['des']} ===")
print(f"origin ({j['x']},{j['y']}) rot={j['rot']} layer={j['layer']}")
print(f"pad abs x[{min(xs)},{max(xs)}] y[{min(ys)},{max(ys)}]")
pads = sorted(set((p["x"], p["pad"][0], p["pad"][1]) for p in j["pins"]))
print("pad cols:", pads)
nn = sorted(set(p["n"] for p in j["pins"]), key=lambda s: int(s))
print("pin numbers:", nn[:8], "...", nn[-4:])
ynet = defaultdict(set)
for p in j["pins"]:
    ynet[p["net"]].add(p["n"])
print("J net groups:", {k: sorted(v, key=int)[:4] for k, v in ynet.items()})
