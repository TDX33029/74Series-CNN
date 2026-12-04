# -*- coding: utf-8 -*-
"""Audit the fresh merged model: pin coverage, connector edges, net sanity."""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(ROOT))


def main():
    model = json.load(open(os.path.join(ROOT, "merged_system_fresh.json"), encoding="utf-8"))
    edges = json.load(open(os.path.join(ROOT, "connector_edges_fresh.json"), encoding="utf-8"))
    pins, nets = model["pins"], model["nets"]
    comps = model["comps"]
    print("boards", model["meta"]["boards"], "comps", len(comps), "nets", len(nets), "pins", len(pins))
    # every comp pin may be absent (unconnected); check pins that exist
    dup = [(p, n) for p, n in pins.items() if p.count(".") < 1]
    print("malformed pins", len(dup))
    # net sizes
    sizes = Counter(len(v) for v in nets.values())
    print("net size distribution", sizes.most_common(8))
    singles = [n for n, v in nets.items() if len(v) == 1]
    print("single-pin nets", len(singles), "sample", singles[:10])
    # power nets
    for n in ("G::GND", "G::+5V", "G::+VLED", "G::LEDPWR_A"):
        print(n, len(nets.get(n, [])))
    # nets with >1 module
    netmods = defaultdict(set)
    for p, n in pins.items():
        b = p.split("|")[0]
        netmods[n].add(b.split("_")[0])
    # connector edges coverage by seam
    es = edges["seams"]
    print("seams", len(es))
    for s in es:
        pairs = s["pairs"]
        if any(p["bad"] for p in pairs):
            print("BAD", s)
    print("edge count", len(edges["edges"]), "expected pins", sum(p["pins"] for s in es for p in s["pairs"]))
    # per-board counts
    bc = Counter(c["board"] for c in comps.values())
    print("boards comp counts", len(bc), sorted(bc.items())[:5], "...")
    # B06R connector maps: ensure every map pin appears
    print("B06R boards", sorted([b for b in bc if b.startswith("B06R")]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
