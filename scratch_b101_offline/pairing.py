#!/usr/bin/env python3
"""Derive LED<->Q<->R<->RP net pairing from board.json pin nets."""
import json, sys, re
from collections import defaultdict

board = json.load(open(sys.argv[1], encoding="utf-8"))
comps = {c["des"]: c for c in board["comps"]}

leds = sorted([c for c in comps.values() if c["des"].startswith("LED")], key=lambda c: c["des"])
qs = [c for c in comps.values() if c["des"].startswith("Q")]
rs = [c for c in comps.values() if c["des"].startswith("R") and not c["des"].startswith("RP")]
rps = [c for c in comps.values() if c["des"].startswith("RP")]

def pinmap(c):
    return {p["n"]: (p.get("net") or "") for p in c["pins"]}

qmap = {c["des"]: pinmap(c) for c in qs}
rmap = {c["des"]: pinmap(c) for c in rs}

# net -> list of (des, pin)
net2pins = defaultdict(list)
for c in comps.values():
    if c["des"].startswith("J"): continue
    for p in c["pins"]:
        n = p.get("net") or ""
        if n: net2pins[n].append((c["des"], p["n"]))

print("=== LED pairing analysis ===")
for led in leds:
    d = led["des"]
    pm = pinmap(led)
    n1, n2 = pm.get("1", ""), pm.get("2", "")
    # Q with pin3 net == n1 or n2
    qs_match = [qd for qd, qm in qmap.items() if qm.get("3") in (n1, n2)]
    # R with any pin net in {n1,n2} or matching Q pin1
    r_direct = []
    for qd in qs_match:
        b = qmap[qd].get("1", "")
        r_direct = [(rd, rm) for rd, rm in rmap.items() if b and b in rm.values()]
    print(f"{d:20s} p1={n1:16s} p2={n2:16s} Q(pin3)={qs_match} Qbase={[qmap[q].get('1') for q in qs_match]} R(pin<=base)={[rd for rd,_ in r_direct]}")
    # also list all nets touching this LED's nets
    for n in (n1, n2):
        if n: print(f"    net {n}: {net2pins.get(n)}")
