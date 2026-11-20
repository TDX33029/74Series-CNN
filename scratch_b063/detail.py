# -*- coding: utf-8 -*-
"""Dump per-comp details: des, fp, pins, nets. And LED nets."""
import json
from collections import defaultdict

bd = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json", encoding="utf-8"))
comps = bd["comps"]

bydes = {c["des"]: c for c in comps}

print("=== U chips ===")
for c in comps:
    if c["des"].startswith("U"):
        nets = [p.get("net", "") for p in c["pins"]]
        print(f"{c['des']:8s} fp={c['fp']:45s} npins={len(c['pins']):2d} rot={c['rot']} x={c['x']:.0f} y={c['y']:.0f}")

print("\n=== LED pad nets ===")
for c in comps:
    if c["des"].startswith("LED"):
        nets = sorted(set(p.get("net", "") for p in c["pins"]))
        print(f"{c['des']:20s} nets={nets} npins={len(c['pins'])}")

print("\n=== Q pads ===")
for c in comps:
    if c["des"].startswith("Q"):
        nets = [f"{p['n']}:{p.get('net','')}" for p in c["pins"]]
        print(f"{c['des']:8s} {nets}")

print("\n=== R/RP pads ===")
for c in comps:
    if c["des"].startswith("R"):
        nets = [f"{p['n']}:{p.get('net','')}" for p in c["pins"]]
        print(f"{c['des']:8s} {nets} fp={c['fp']}")

print("\n=== J header ===")
j = bydes[[d for d in bydes if d.startswith("J")][0]]
xs = [p["x"] for p in j["pins"]]
ys = [p["y"] for p in j["pins"]]
print(f"{j['des']} fp={j['fp']} x={j['x']} y={j['y']} rot={j['rot']}")
print(f"J pins pad x[{min(xs)},{max(xs)}] y[{min(ys)},{max(ys)}]")
netsj = defaultdict(list)
for p in j["pins"]:
    netsj[p.get("net", "")].append(p["n"])
print("J nets:", {k: len(v) for k, v in netsj.items()})
