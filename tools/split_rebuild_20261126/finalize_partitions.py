"""Final, valid partitions for 74CNN-BRD board split/rebuild.

Fixes the earlier draft problems:
  - works PER SOURCE BOARD so repeated refs (LED21011 etc. across boards) are
    never double-assigned;
  - every ref of every source board is assigned to exactly one new board;
  - LED/Q/R modules follow the U that drives them (user requirement);
  - sizes 64-pin HDR-TH headers per new board: ceil(signal_nets / 54), each
    header carrying the mandated 4GND + 4x+5V + 2VLED power pins.

Outputs partitions/<group>_final.json.  Run: python -I finalize_partitions.py
"""
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIM = os.path.join(ROOT, "Simulation", "eda_export")
sys.path.insert(0, SIM)
from merge_boards import parse_protel2  # noqa: E402

PART = os.path.join(HERE, "partitions")
PWR = {"GND", "+5V", "+VLED", "+3V3"}
SIG_PER_HEADER = 54

JOBS = [
    ("B04_2_3", ["B04-2_CONV1", "B04-3_CONV1"], 2, ["B04-2A", "B04-2B", "B04-2C", "B04-2D"]),
    ("B06", ["B06-%d_CONV2" % i for i in range(1, 8)], 2, None),
    ("B07_1", ["B07-1_POOL2"], 2, ["B07-1A", "B07-1B"]),
    ("B08", ["B08-%d_FC1" % i for i in range(1, 7)], 2, None),
    ("B09", ["B09-%d_FC2" % i for i in range(1, 7)], 2, None),
    ("B10", ["B10-%d_ARGMAX" % i for i in range(1, 3)], 2, None),
]


def modules_of(comps, nets):
    """Return list of ref-sets joined by $-local nets."""
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for n, pins in nets.items():
        if not n.startswith("$"):
            continue
        refs = sorted(set(r for r, pp in pins))
        for r in refs[1:]:
            union(refs[0], r)
    g = defaultdict(list)
    for r in comps:
        g[find(r)].append(r)
    return [set(v) for v in g.values()]


def split_one(board, k):
    comps, nets = parse_protel2(os.path.join(SIM, "boards", board + ".txt"))
    us = sorted(r for r in comps if r.startswith("U"))
    mods = modules_of(comps, nets)
    netrefs = {}
    for n, pins in nets.items():
        netrefs[n] = set(r for r, pp in pins)

    def primary_key(unit):
        nums = [int("".join(ch for ch in r if ch.isdigit()) or 0) for r in unit]
        return min(nums)

    # units = every U chip + every LED module (LED/Q/R bound by $-nets)
    units = [set([u]) for u in us] + [set(m) for m in mods]
    units.sort(key=primary_key)
    weights = [len(u) for u in units]
    total = sum(weights)
    # contiguous split by cumulative weight -> keeps numbered functions together
    # while balancing the number of components on each new board
    sets = [set() for _ in range(k)]
    target = total / k
    idx = 0
    acc = 0
    for i in range(k):
        limit = target * (i + 1)
        while idx < len(units) and (acc + weights[idx] <= limit or i == k - 1):
            sets[i].update(units[idx])
            acc += weights[idx]
            idx += 1
    # attach remaining refs (shared RP, stray R/C, connector) to the smallest set
    assigned = set().union(*sets)
    for r in comps:
        if r in assigned:
            continue
        smallest = min(range(k), key=lambda i: len(sets[i]))
        sets[smallest].add(r)
    return sets


def name_for(group, src, i, templates):
    if templates:
        return templates[i]
    # B06-1_CONV2 -> B06-1A_CONV2 etc using index within group
    base = src.rsplit("_", 1)[0]
    suf = src.rsplit("_", 1)[1] if "_" in src else ""
    return base + chr(ord("A") + i) + ("_" + suf if suf else "")


def main():
    summary = {}
    for group, srcs, k, templates in JOBS:
        boards = []
        name_i = 0
        for src in srcs:
            sets = split_one(src, k)
            for i, mem in enumerate(sets):
                if templates:
                    nm = templates[name_i] if name_i < len(templates) \
                        else "%s-X%d" % (src, i)
                else:
                    nm = name_for(group, src, i, None)
                name_i += 1
                boards.append({
                    "source": src,
                    "members": sorted(mem),
                    "name": nm,
                })
        # unique names check
        names = [b["name"] for b in boards]
        assert len(names) == len(set(names)), (group, names)
        # connector budget: nets touching this board that are J nets or cut
        srcinfo = {}
        for src in srcs:
            c, nets = parse_protel2(os.path.join(SIM, "boards", src + ".txt"))
            jn = set()
            nr = {}
            for n, pins in nets.items():
                nr[n] = set(r for r, p in pins)
                if not n.startswith("$") and any(r.startswith("J") for r in nr[n]):
                    jn.add(n)
            srcinfo[src] = (jn, nr)
        for b in boards:
            mem = set(b["members"])
            jn, nr = srcinfo[b["source"]]
            needed = set()
            for n, refs in nr.items():
                if n.startswith("$"):
                    continue
                if not refs & mem:
                    continue
                # former backplane net, or cut between sibling boards
                sibling = False
                for other in boards:
                    if other["source"] != b["source"] or other is b:
                        continue
                    if refs & set(other["members"]):
                        sibling = True
                        break
                if n in jn or sibling:
                    needed.add(n)
            b["signal_nets"] = len(needed)
            b["headers"] = max(1, math.ceil(len(needed) / SIG_PER_HEADER))
            b["pin_nets"] = sorted(needed)
        out = {"group": group, "source_boards": srcs,
               "headers_per_board": "ceil(signal_nets/54), each with 4GND+4x5V+2VLED",
               "new_boards": boards}
        path = os.path.join(PART, group + "_final.json")
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("%-8s boards=%d names=%s" % (group, len(boards), names))
        for b in boards:
            print("   %-16s members=%3d signals=%3d headers=%d" % (
                b["name"], len(b["members"]), b["signal_nets"], b["headers"]))
        summary[group] = out


if __name__ == "__main__":
    main()
