# -*- coding: utf-8 -*-
"""Read-only independent checker for B05-B10 60p physical-pad audit.

No writes, no EDA. Prints counts and key pair evidence.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PADS = os.path.join(ROOT, "connector_pads_fresh.json")
PROJECTS = os.path.join(
    os.path.dirname(os.path.dirname(ROOT)),
    "tools", "split_rebuild_20261126", ".work", "auth", "split_projects.json",
)
POWER = ("GND", "+5V", "+VLED")
SKIP = ("SPARE", "$", "AUTO_")
DY = -2817.4
TOL = 0.5
GROUPS = [
    ("B05", "B05A_POOL1"), ("B06", "B06A_CONV2"), ("B07", "B07A_POOL2"),
    ("B08", "B08A_FC1"), ("B09", "B09A_FC2"), ("B10", "B10A_ARGMAX"),
]


def conn(rows, board, ref):
    return next((c for c in rows.get(board, {}).get("connectors", [])
                 if c["designator"] == ref), None)


def sig(c):
    return sum(1 for p in c["pads"] if p["net"] and p["net"] not in POWER
               and not p["net"].startswith(SKIP))


def status(a, b):
    coinc = []
    for q in a["pads"]:
        m = min(b["pads"], key=lambda z: (z["x"] - q["x"]) ** 2 + ((z["y"] + DY) - q["y"]) ** 2)
        d = math.hypot(q["x"] - m["x"], (m["y"] + DY) - q["y"])
        if d <= TOL:
            coinc.append((q, m, d))
    if len(coinc) < 60:
        return "NO_GEOMETRY", coinc
    same_pin = sum(1 for q, m, d in coinc if q["n"] == m["n"])
    same_net = sum(1 for q, m, d in coinc if q["net"] == m["net"])
    if same_pin == 60 and same_net == 60:
        return "PASS", coinc
    return "PIN_ORDER_SWAP", coinc


def main():
    rows = {r["board"]: r for r in json.load(open(PADS, encoding="utf-8"))}
    meta = json.load(open(PROJECTS, encoding="utf-8"))
    results = []
    for module, group in GROUPS:
        boards = list(meta[group]["boards"].keys())
        for i in range(len(boards) - 1):
            up, dn = boards[i], boards[i + 1]
            for u, l in (("J3", "J1"), ("J4", "J2")):
                a, b = conn(rows, up, u), conn(rows, dn, l)
                if not a or not b:
                    results.append((module, up, dn, u, l, "MISSING", 0, 0, 0))
                    continue
                st, coinc = status(a, b)
                results.append((module, up, dn, u, l, st, len(coinc),
                                sum(1 for q, m, d in coinc if q["n"] == m["n"]),
                                sum(1 for q, m, d in coinc if q["net"] == m["net"])))

    print("pairs", len(results))
    for st in ("PASS", "PIN_ORDER_SWAP", "NO_GEOMETRY", "MISSING"):
        print(st, sum(1 for r in results if r[5] == st))

    print("\nkey B06/B09 J3:")
    for r in results:
        if r[5] == "PIN_ORDER_SWAP":
            print(r[:6])
            a = conn(rows, r[1], r[3])
            b = conn(rows, r[2], r[4])
            for pin in ("59", "60"):
                q = next(p for p in a["pads"] if p["n"] == pin)
                m = min(b["pads"], key=lambda z: (z["x"] - q["x"]) ** 2 + ((z["y"] + DY) - q["y"]) ** 2)
                print("  J3-%s %s -> J1-%s %s" % (q["n"], q["net"], m["n"], m["net"]))

    print("\n7 no-geometry pairs:")
    for r in results:
        if r[5] == "NO_GEOMETRY":
            a = conn(rows, r[1], r[3])
            b = conn(rows, r[2], r[4])
            print("%s %s -> %s %s  sig %d/%d" % (
                r[1], r[3], r[2], r[4], sig(a), sig(b)))

    print("\nB05:")
    for r in results:
        if r[0] == "B05":
            print(r[1], r[3], "->", r[2], r[4], r[5], r[6])


if __name__ == "__main__":
    main()
