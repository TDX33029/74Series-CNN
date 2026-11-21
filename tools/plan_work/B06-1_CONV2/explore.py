# -*- coding: utf-8 -*-
"""Explore B06-1_CONV2 board data package: comps, pins, nets, outline."""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DATA = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-1_CONV2_board.json"
d = json.load(open(DATA, encoding='utf-8'))

print("top keys:", list(d.keys()))
print("board:", d.get("board"), "uuid:", d.get("pcbUuid") or d.get("uuid"))
ol = d.get("outline")
print("outline:", json.dumps(ol)[:400])

comps = d.get("comps", [])
print("n comps:", len(comps))

# footprint summary
from collections import Counter
fps = Counter()
kinds = {"U": [], "LED": [], "Q": [], "R": [], "RP": [], "J": [], "OTHER": []}
for c in comps:
    des = c["des"]
    fp = c.get("fp", "")
    fps[fp] += 1
    if des.startswith("U"): kinds["U"].append(des)
    elif des.startswith("LED"): kinds["LED"].append(des)
    elif des.startswith("Q"): kinds["Q"].append(des)
    elif des.startswith("RP"): kinds["RP"].append(des)
    elif des.startswith("R"): kinds["R"].append(des)
    elif des.startswith("J"): kinds["J"].append(des)
    else: kinds["OTHER"].append(des)

print("\nfootprints:")
for fp, n in sorted(fps.items()):
    print("  %-24s %d" % (fp, n))
print("\nkind counts:", {k: len(v) for k, v in kinds.items()})
print("U list:", sorted(kinds["U"]))
print("LED list:", sorted(kinds["LED"]))
print("Q list:", sorted(kinds["Q"]))
print("R list:", sorted(kinds["R"]))
print("RP list:", sorted(kinds["RP"]))
print("J list:", sorted(kinds["J"]))
print("OTHER:", sorted(kinds["OTHER"]))

# per-comp geometry summary for chips
print("\n--- chip details (U*) ---")
for c in comps:
    des = c["des"]
    if not des.startswith("U"): continue
    pins = c.get("pins", [])
    print("%s fp=%s rot=%s layer=%s npins=%d" % (des, c.get("fp"), c.get("rot"), c.get("layer"), len(pins)))

print("\n--- LED details ---")
for c in comps:
    if c["des"].startswith("LED"):
        pins = c.get("pins", [])
        nets = [p.get("net") for p in pins]
        print("%s fp=%s nets=%s pads=%s" % (c["des"], c.get("fp"), nets, [(round(p["x"],1), round(p["y"],1), p.get("shape"), p.get("w"), p.get("h")) for p in pins]))

print("\n--- sample pin structure (first comp first pin) ---")
print(json.dumps(comps[0]["pins"][0], ensure_ascii=False))
