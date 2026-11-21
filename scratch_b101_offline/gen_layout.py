#!/usr/bin/env python3
"""Generate B10-1_ARGMAX full stage A+B layout.json (offline only)."""
import json, sys, re, math
from collections import defaultdict

board_path = sys.argv[1]
out_path = sys.argv[2]

board = json.load(open(board_path, encoding="utf-8"))
comps = {c["des"]: c for c in board["comps"]}

def pinmap(c):
    return {p["n"]: (p.get("net") or "") for p in c["pins"]}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or "")
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)

def padHS_R(c):
    """After rot90: pad-column half-spacing HS = max |offY|; pad radius R = max(pad dim)/2."""
    hs = 0.0; r = 0.0
    for p in c["pins"]:
        hs = max(hs, abs(p["y"] - c["y"]))
        pa = p.get("pad") or []
        if len(pa) >= 3:
            r = max(r, max(pa[1], pa[2]) / 2)
    # also body half width from fp W (mm) as sanity (not needed)
    return hs, r

def bodyL(c):
    L, W = fpLW(c.get("fp"))
    return L

# ---------------------------------------------------------------- pairing
leds = sorted([c for c in comps.values() if c["des"].startswith("LED")], key=lambda c: c["des"])
qcomps = [c for c in comps.values() if c["des"].startswith("Q")]
rcomps = [c for c in comps.values() if c["des"].startswith("R") and not c["des"].startswith("RP")]
rpcomps = [c for c in comps.values() if c["des"].startswith("RP")]
qmap = {c["des"]: pinmap(c) for c in qcomps}
rmap = {c["des"]: pinmap(c) for c in rcomps}
rpmap = {c["des"]: pinmap(c) for c in rpcomps}
ledmap = {c["des"]: pinmap(c) for c in leds}

used_q, used_r = set(), set()
pairs = {}  # led -> dict(q=,r_vled=,r_sig=)
for led in leds:
    d = led["des"]
    pm = ledmap[d]
    if re.match(r'^LEDP\d', d):
        # power LED -> RP by LEDPWR_A net
        ln = pm.get("2", "")
        rp = next((rd for rd, rm in rpmap.items() if ln and ln in rm.values()), None)
        pairs[d] = {"rp": rp}
        continue
    n1, n2 = pm.get("1", ""), pm.get("2", "")
    qs = [qd for qd, qm in qmap.items() if qm.get("3") == n1]
    assert len(qs) == 1, (d, n1, qs)
    qd = qs[0]; used_q.add(qd)
    base = qmap[qd].get("1", "")
    # R whose one pin is base net, other is a named signal (not +VLED) -> signal R
    r_sig = [rd for rd, rm in rmap.items() if rd not in used_r and base and base in rm.values()]
    assert len(r_sig) == 1, (d, "sig", base, r_sig)
    rd_sig = r_sig[0]; used_r.add(rd_sig)
    # R whose one pin is LED pin2 net and other is +VLED -> VLED R
    r_vled = [rd for rd, rm in rmap.items() if rd not in used_r and n2 and n2 in rm.values() and "+VLED" in rm.values()]
    assert len(r_vled) == 1, (d, "vled", n2, r_vled)
    rd_vled = r_vled[0]; used_r.add(rd_vled)
    pairs[d] = {"q": qd, "r_sig": rd_sig, "r_vled": rd_vled}

assert len(used_q) == 35 and len(used_r) == 70, (len(used_q), len(used_r))
print(f"pairing OK: {len(pairs)} LEDs, Q used {len(used_q)}/35, R used {len(used_r)}/70")

# ---------------------------------------------------------------- LED grouping/order
def group_of(name):
    if re.match(r'^LEDP\d', name): return "PWR"
    n = name[4:]
    data_keys = ("DATA", "ADDR", "RESULT", "PSUM", "SCORE")
    ctrl_keys = ("BUSY", "DONE", "CLK", "REQ", "MEM", "RESET", "BC", "BYTE", "LD", "EQ", "GT", "LT", "S_", "D_", "ARGMAX")
    for k in data_keys:
        if k in n: return "DATA"
    for k in ("MEM", "ACK", "REQ"):
        if k in n: return "CTRL"
    return "CTRL"

groups = {"DATA": [], "CTRL": [], "PWR": []}
for led in leds:
    groups[group_of(led["des"])].append(led["des"])
for g in groups: groups[g].sort()
for g in ("DATA", "CTRL", "PWR"):
    print(f"group {g}: {len(groups[g])} -> {groups[g]}")

PITCH = 84.0
CROSS = 154.0
LED_X = 3845.5
LED_TOP = -80.0
order = []
y = LED_TOP
for gi, g in enumerate(("DATA", "CTRL", "PWR")):
    for j, name in enumerate(groups[g]):
        if j > 0:
            y -= PITCH
        order.append((name, y, g))
    if gi < 2:
        y -= CROSS
# shift so bottom LED = -3160 (sanity)
print(f"LED y: top={order[0][1]} bottom={order[-1][1]} count={len(order)}")
assert order[-1][1] > -3188, "LED too low"

Q_X_EVEN, Q_X_ODD = 3490.0, 3575.0
R_SIG_X, R_VLED_X, RP_X = 3220.0, 3280.0, 3535.0

layout = {}
# LEDs
for name, ly, g in order:
    layout[name] = {"x": LED_X, "y": round(ly, 2), "rot": 0, "layer": 1}
# Q/R/RP (Q x staggered by 85 mil so adjacent SOT-23 bodies/pads don't collide at 84 pitch)
qidx = 0
for name, ly, g in order:
    p = pairs[name]
    if "q" in p:
        qx = Q_X_EVEN if qidx % 2 == 0 else Q_X_ODD
        layout[p["q"]] = {"x": qx, "y": round(ly, 2), "rot": 90, "layer": 2}
        layout[p["r_sig"]] = {"x": R_SIG_X, "y": round(ly, 2), "rot": 90, "layer": 2}
        layout[p["r_vled"]] = {"x": R_VLED_X, "y": round(ly, 2), "rot": 90, "layer": 2}
        qidx += 1
    else:
        layout[p["rp"]] = {"x": RP_X, "y": round(ly, 2), "rot": 90, "layer": 2}

# ---------------------------------------------------------------- U columns
ucomps = [c for c in comps.values() if c["des"].startswith("U")]
# ideal y from J-connected nets
jcomp = next(c for c in comps.values() if c["des"].startswith("J"))
jnet_y = defaultdict(list)
for p in jcomp["pins"]:
    if p.get("net"): jnet_y[p["net"]].append(p["y"])
def ideal_y(c):
    ys = []
    for p in c["pins"]:
        n = p.get("net")
        if n in jnet_y: ys.extend(jnet_y[n])
    if ys: return sum(ys) / len(ys)
    return c["y"]
def jnet_count(c):
    return sum(1 for p in c["pins"] if p.get("net") in jnet_y)

for c in ucomps:
    c["_iy"] = ideal_y(c)
    c["_jc"] = jnet_count(c)
    c["_L"] = bodyL(c)
    c["_hs"], c["_r"] = padHS_R(c)

# sort columns by J connectivity (desc) then by des
ucomps.sort(key=lambda c: (-c["_jc"], c["des"]))
NCOL = 8
GAP = 6.0  # full 4-chip columns: 4~6 mil allowed; others 8 mil in placement

# composition packing: 8 "large" (PDIP-20, L>900) + 20 "small".
# 4 columns of (2 large + 1 small); 4 columns of (4 small).
large = sorted([c for c in ucomps if c["_L"] > 900], key=lambda c: (-c["_jc"], -c["_iy"], c["des"]))
small = sorted([c for c in ucomps if c["_L"] <= 900], key=lambda c: (-c["_jc"], -c["_iy"], c["des"]))
assert len(large) == 8 and len(small) == 20, (len(large), len(small))
cols = [[] for _ in range(NCOL)]
for i, c in enumerate(large):
    cols[i % 4].append(c)          # 2 large per column in C1..C4
for i, c in enumerate(small[:4]):
    cols[i].append(c)              # 1 small per column in C1..C4
for i, c in enumerate(small[4:]):
    cols[4 + i // 4].append(c)     # 4 small per column in C5..C8
for i, col in enumerate(cols):
    col.sort(key=lambda c: (-c["_iy"], c["des"]))  # top (larger y) first
COLS_X = [400.0, 830.0, 1260.0, 1690.0, 2120.0, 2550.0, 2980.0, 3530.0]

colHS = [max(c["_hs"] for c in col) for col in cols]
colR = [max(c["_r"] for c in col) for col in cols]
print("COLS_X", COLS_X)
print("colHS", [round(v,1) for v in colHS], "colR", [round(v,1) for v in colR])
# verify horizontal pad clearance between adjacent columns
for i in range(1, NCOL):
    gapx = COLS_X[i] - COLS_X[i-1] - colHS[i-1] - colHS[i] - colR[i-1] - colR[i]
    print(f"  C{i}->C{i+1} horizontal pad gap = {gapx:.1f} mil")
    assert gapx >= 10, (i, gapx)

colgap = [10.0 if len(col) == 3 else 6.0 for col in cols]
for i, col in enumerate(cols):
    total = sum(c["_L"] for c in col) + colgap[i] * (len(col) - 1)
    print(f"col{i+1} x={COLS_X[i]} n={len(col)} total={total:.1f} gap={colgap[i]} :: " + " ".join(c["des"] for c in col))

# place within column, vertically centered, y downward negative
for i, col in enumerate(cols):
    g = colgap[i]
    total = sum(c["_L"] for c in col) + g * (len(col) - 1)
    assert total < 3228.3465 - 20, (i, total)
    top_edge = -(3228.3465 - total) / 2  # negative y of content top edge
    cy = top_edge - col[0]["_L"] / 2  # center of first chip
    for k, c in enumerate(col):
        layout[c["des"]] = {"x": COLS_X[i], "y": round(cy, 2), "rot": 90, "layer": 1}
        if k + 1 < len(col):
            cy -= c["_L"] / 2 + g + col[k + 1]["_L"] / 2

json.dump(layout, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"wrote {out_path}: entries={len(layout)}")
