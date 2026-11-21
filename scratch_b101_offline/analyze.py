#!/usr/bin/env python3
"""Analyze B10-1 board JSON (untrusted data) — run with python -I."""
import json, sys, re
from collections import Counter, defaultdict

board = json.load(open(sys.argv[1], encoding="utf-8"))
print("top keys:", list(board.keys()))
print("doc:", board.get("doc"))
print("outline:", board.get("outline"))
print("nPads:", board.get("nPads"), "allPads:", len(board.get("allPads", [])))
comps = board["comps"]
print("comps:", len(comps))

def kind(des):
    for k in ("LED", "RP", "U", "Q", "R", "J"):
        if des.startswith(k):
            return k
    return "?"

cnt = Counter(kind(c["des"]) for c in comps)
print("counts:", dict(cnt))

# footprint stats per kind
fps = defaultdict(Counter)
for c in comps:
    fps[kind(c["des"])][c.get("fp")] += 1
for k, cc in fps.items():
    print(f"fp[{k}]:", dict(cc))

# U details
print("\n=== U list (des fp x y rot layer #pins) ===")
for c in sorted((c for c in comps if kind(c["des"]) == "U"), key=lambda c: c["des"]):
    pins = c.get("pins", [])
    nets = [p.get("net", "") for p in pins]
    jcnt = sum(1 for n in nets if n and not n.startswith("$") and "UNCONNECTED" not in n)
    print(f"{c['des']:10s} {c.get('fp',''):40s} x={c['x']:9.2f} y={c['y']:9.2f} rot={c.get('rot')} layer={c.get('layer')} pins={len(pins)} named_nets={jcnt}")

# pad shape stats per footprint
print("\n=== pad shapes per footprint (representative) ===")
seen = set()
for c in comps:
    fp = c.get("fp")
    if fp in seen: continue
    seen.add(fp)
    pads = Counter()
    offs = []
    for p in c.get("pins", []):
        pa = p.get("pad") or []
        pads[tuple(pa[:2]) if pa else ()] += 1
        offs.append((round(p["x"] - c["x"], 2), round(p["y"] - c["y"], 2)))
    xs = sorted(set(o[0] for o in offs)); ys = sorted(set(o[1] for o in offs))
    print(f"{fp}: padshapes={dict(pads)} nPins={len(offs)} offX={xs[:12]}{'...' if len(xs)>12 else ''} offY={ys[:12]}{'...' if len(ys)>12 else ''}")
