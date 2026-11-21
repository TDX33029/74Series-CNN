# -*- coding: utf-8 -*-
"""Dump full pin/net info for B06-1_CONV2 and measure pad geometry."""
import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DATA = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-1_CONV2_board.json"
d = json.load(open(DATA, encoding='utf-8'))
comps = d["comps"]
bydes = {c["des"]: c for c in comps}

def fmt_pad(p):
    pad = p.get("pad")
    if pad is None:
        return "None"
    return "/".join(str(v) for v in pad)

print("--- LED pin geometry (rot-0 baseline) ---")
for c in comps:
    if not c["des"].startswith("LED"): continue
    pins = c["pins"]
    rel = []
    for p in pins:
        rel.append((round(p["x"]-c["x"],1), round(p["y"]-c["y"],1), fmt_pad(p)))
    print(c["des"], "rot=%s" % c["rot"], "abs=(%.1f,%.1f)" % (c["x"], c["y"]), "relpads=", rel)

print("\n--- Q pin geometry ---")
for c in comps:
    if not c["des"].startswith("Q"): continue
    pins = c["pins"]
    rel = [(p["n"], round(p["x"]-c["x"],1), round(p["y"]-c["y"],1), fmt_pad(p), p["net"]) for p in pins]
    print(c["des"], "rot=%s" % c["rot"], rel)

print("\n--- R pin geometry (first 3 + R1..R5) ---")
shown = 0
for c in comps:
    des = c["des"]
    if not des.startswith("R") or des.startswith("RP"): continue
    if shown < 3 or des in ("R1","R2","R3","R4","R5"):
        pins = c["pins"]
        rel = [(p["n"], round(p["x"]-c["x"],1), round(p["y"]-c["y"],1), fmt_pad(p), p["net"]) for p in pins]
        print(des, c["fp"], "rot=%s" % c["rot"], rel)
        shown += 1

print("\n--- RP1 pin geometry ---")
c = bydes["RP1"]
rel = [(p["n"], round(p["x"]-c["x"],1), round(p["y"]-c["y"],1), fmt_pad(p), p["net"]) for p in c["pins"]]
print(c["des"], c["fp"], "rot=%s" % c["rot"], rel)

print("\n--- J20501 pins (64) summary ---")
c = bydes["J20501"]
pins = c["pins"]
xs = sorted(set(round(p["x"],1) for p in pins))
ys = sorted(set(round(p["y"],1) for p in pins))
print("xs:", xs, "ys range:", min(ys), max(ys), "count:", len(pins))
nets = [p["net"] for p in pins]
print("nets:", nets)

print("\n--- U pin geometry (rot-corrected half-span/half-length/pad sizes) ---")
import math
for c in comps:
    des = c["des"]
    if not des.startswith("U"): continue
    pins = c["pins"]
    # current placement rot
    rot = c.get("rot", 0)
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    # transform abs pin -> rel to comp origin, then undo rotation to get footprint-local coords
    locals_ = []
    for p in pins:
        dx, dy = p["x"]-c["x"], p["y"]-c["y"]
        # EDA rot convention (CCW in y-down coords as used by lceda): x' = dx*cos - dy*sin? We just need extents.
        # Try both conventions, pick one where pin rows/columns align nicely.
        for conv in range(2):
            if conv == 0:
                lx = dx*ca + dy*sa; ly = -dx*sa + dy*ca
            else:
                lx = dx*ca - dy*sa; ly = dx*sa + dy*ca
            locals_.append((lx, ly, conv))
    # measure spans for conv 0 and 1
    out = []
    for conv in (0,1):
        pts = [(lx,ly) for (lx,ly,cv) in locals_ if cv==conv]
        xs = [pt[0] for pt in pts]; ys = [pt[1] for pt in pts]
        out.append("conv%d spanX=%.1f spanY=%.1f" % (conv, max(xs)-min(xs), max(ys)-min(ys)))
    padsz = set(fmt_pad(p) for p in pins)
    print(des, c["fp"], "rot=%s" % rot, "npins=%d" % len(pins), out, "pads=", sorted(padsz))
