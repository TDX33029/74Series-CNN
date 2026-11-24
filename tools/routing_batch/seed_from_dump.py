#!/usr/bin/env python3
"""Convert existing copper in a `pcb dump --include-copper` snapshot into a
plan-apply-style seed file for tools/B06_batch/route_b062/route_remaining.py.

Seeding makes already-routed nets protected obstacles, so the offline router
only plans the still-unconnected signal nets and respects real copper
clearance instead of routing on an empty board.

Usage:
  python -I tools/routing_batch/seed_from_dump.py <board_dump.json> <seed.json>
"""
import argparse
import json
from collections import OrderedDict

LAYERS = [1, 2, 15, 16, 17, 18]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("out")
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding="utf-8"))
    copper = dump.get("copper") or {}
    nets = OrderedDict()

    def entry(net):
        return nets.setdefault(net, {"net": net, "width": 10,
                                     "lines": [], "vias": []})

    for ln in copper.get("lines") or []:
        net = (ln.get("net") or "").strip()
        layer = ln.get("layer")
        if not net or layer not in LAYERS:
            continue
        entry(net)["lines"].append({
            "Layer": LAYERS.index(layer),
            "X1": ln.get("startX"), "Y1": ln.get("startY"),
            "X2": ln.get("endX"), "Y2": ln.get("endY"),
        })

    for v in copper.get("vias") or []:
        net = (v.get("net") or "").strip()
        if not net:
            continue
        entry(net)["vias"].append([v.get("x"), v.get("y")])

    out = [e for e in nets.values() if e["lines"] or e["vias"]]
    json.dump(out, open(args.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("seed nets=%d lines=%d vias=%d -> %s" % (
        len(out),
        sum(len(e["lines"]) for e in out),
        sum(len(e["vias"]) for e in out), args.out))


if __name__ == "__main__":
    main()
