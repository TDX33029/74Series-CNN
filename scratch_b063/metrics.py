# -*- coding: utf-8 -*-
"""Report metrics: min gaps, per-column summary, module mapping, outline checks."""
import json, math
from collections import defaultdict

bd = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json", encoding="utf-8"))
plan = json.load(open(r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/B06-3_CONV2/plan.json", encoding="utf-8"))
comps = {c["des"]: c for c in bd["comps"]}

def rot_xy(dx, dy, deg):
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    return (dx * c + dy * s, -dx * s + dy * c)

def pad_half(w, h, deg):
    d = abs(((deg % 180) + 180) % 180)
    if d < 45 or d > 135:
        return w / 2.0, h / 2.0
    return h / 2.0, w / 2.0

orig = comps
pl = {p["des"]: p for p in plan["placements"]}
world = []
for des, p in pl.items():
    c = orig[des]
    dxr = p["rot"] - c["rot"]
    for pin in c["pins"]:
        relx, rely = pin["x"] - c["x"], pin["y"] - c["y"]
        if abs(dxr) > 0.01:
            relx, rely = rot_xy(relx, rely, dxr)
        wx, wy = p["x"] + relx, p["y"] + rely
        pw, ph = pad_half(pin["pad"][1], pin["pad"][2], pin.get("rot", 0) + dxr)
        layer = 1 if p["layer"] == 1 else 2
        world.append((des, layer, wx, wy, pw, ph, pin.get("net", "")))

# min same-layer edge gap
worst = []
front, back = [], []
for w in world:
    (front if w[1] == 1 else back).append(w)
minsep = 1e9; minpair = None
for i in range(len(world)):
    _, l1, x1, y1, a1, b1, n1 = world[i]
    for j in range(i + 1, len(world)):
        _, l2, x2, y2, a2, b2, n2 = world[j]
        if l1 != l2 or (n1 and n1 == n2):
            continue
        sep = max(abs(x1 - x2) - (a1 + a2), abs(y1 - y2) - (b1 + b2))
        if sep < minsep:
            minsep = sep; minpair = (world[i][0], world[j][0])
print(f"min same-layer edge gap: {minsep:.2f} between {minpair}")

minfb = 1e9; fbpair = None
for b in back:
    for f in front:
        d = math.hypot(b[2] - f[2], b[3] - f[3])
        if d < minfb:
            minfb = d; fbpair = (b[0], f[0])
print(f"min back-SMD vs front-TH center dist: {minfb:.2f} between {fbpair}")

# board margins
ox0, ox1 = 0.0, 3937.0079
oy0, oy1 = -3228.3465, 0.0
mmin = 1e9; mpair = None
for des, l, x, y, a, b, n in world:
    d = min(x - a - ox0, ox1 - x - a, y - b - oy0, oy1 - y - b)
    if d < mmin:
        mmin = d; mpair = (des, round(x), round(y))
print(f"min pad-edge to outline margin: {mmin:.2f} at {mpair}")
print(f"LED right pad edge: {3845.5 + 50 + 27.55:.2f}, margin to right outline: {ox1 - 3923.05:.2f}")

# per-column chip summary
cols = defaultdict(list)
for des, p in pl.items():
    if des.startswith("U"):
        cols[round(p["x"], 1)].append((p["y"], des, p["rot"]))
print("\n=== chip columns ===")
for x in sorted(cols):
    items = sorted(cols[x], reverse=True)
    print(f"x={x}: " + ", ".join(f"{d}@{y}" for y, d, r in items))

# module mapping
print("\n=== module rows (LED -> Q/R1k/R10k) ===")
rows = []
for d, p in pl.items():
    if d.startswith("LED"):
        y = p["y"]
        q = [k for k, v in pl.items() if k.startswith("Q") and v["y"] == y]
        r = sorted(k for k, v in pl.items() if k.startswith("R") and not k.startswith("RP") and v["y"] == y)
        rp = [k for k, v in pl.items() if k.startswith("RP") and v["y"] == y]
        rows.append((y, d, q, r, rp))
for y, d, q, r, rp in sorted(rows):
    print(f"y={y:8.1f}  {d:20s} Q={','.join(q) or '-':8s} R={','.join(r) or '-':22s} RP={','.join(rp) or '-'}")

# back x usage
bx = defaultdict(int)
for des, p in pl.items():
    if p["layer"] == 2:
        bx[p["x"]] += 1
print("\nback-side x columns:", dict(sorted(bx.items())))
