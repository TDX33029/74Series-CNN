# -*- coding: utf-8 -*-
"""Chip net analysis: per-chip nets, chip-pair weights, J-facing signals."""
import json
from collections import defaultdict, Counter

bd = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json", encoding="utf-8"))
comps = bd["comps"]

POWER = {"GND", "VCC", "+5V", "+VLED"}

# pin rot check
rots = Counter()
for c in comps:
    for p in c["pins"]:
        rots[(c["fp"], p.get("rot", 0))] += 1
print("pin rots by fp:", dict(rots))

chips = [c for c in comps if c["des"].startswith("U")]
chipnets = {}
for c in chips:
    chipnets[c["des"]] = set(p["net"] for p in c["pins"] if p["net"] and p["net"] not in POWER)

# chip-pair weights via shared nets
w = defaultdict(int)
net2chips = defaultdict(list)
for d, ns in chipnets.items():
    for n in ns:
        net2chips[n].append(d)
for n, ds in net2chips.items():
    for i in range(len(ds)):
        for j in range(i + 1, len(ds)):
            w[tuple(sorted((ds[i], ds[j])))] += 1

print("\n=== chip-pair shared-net weights (>=2) ===")
for pair, wt in sorted(w.items(), key=lambda kv: -kv[1]):
    if wt >= 2:
        print(f"  {pair[0]}-{pair[1]}: {wt}")

# chips touching J nets
j = [c for c in comps if c["des"].startswith("J")][0]
jnets = set(p["net"] for p in j["pins"]) - POWER
print("\n=== chips touching J nets ===")
for d in sorted(chipnets):
    touch = chipnets[d] & jnets
    if touch:
        print(f"  {d}: {sorted(touch)}")

print("\n=== per-chip nets ===")
for d in sorted(chipnets):
    print(f"  {d}: {sorted(chipnets[d])}")

# net fanout among chips
print("\n=== nets shared by >=3 chips ===")
for n, ds in sorted(net2chips.items()):
    if len(ds) >= 3:
        print(f"  {n}: {ds}")
