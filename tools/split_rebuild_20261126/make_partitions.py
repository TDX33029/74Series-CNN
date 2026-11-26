"""Build concrete partitions for the 74CNN-BRD split/rebuild.

Strategy: each congested source PCB is split into 2 new PCBs by a
connectivity-aware balanced cut over U chips (spectral-lite: grow two seeds
by strongest low-fanout net coupling, then swap to minimize cut nets).  LED
modules (LED/Q/R bound by $-local nets) follow the U that drives them.  The
result is checked against the area budget and the 54-signal-pin budget.

Outputs partitions/<group>_partition.json with per-new-board component lists.
No EDA access.  Run with: python -I make_partitions.py
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIM_EXPORT = os.path.join(ROOT, "Simulation", "eda_export")
sys.path.insert(0, SIM_EXPORT)
from merge_boards import parse_protel2  # noqa: E402

PART = os.path.join(HERE, "partitions")
os.makedirs(PART, exist_ok=True)
PWR = {"GND", "+5V", "+VLED", "+3V3"}
AREA_LIMIT = 6500.0
PIN_LIMIT = 54

# (group, source boards, new board name template)
JOBS = [
    ("B04_2_3", ["B04-2_CONV1", "B04-3_CONV1"],
     ["B04-2A_CONV1", "B04-2B_CONV1", "B04-2C_CONV1"]),
    ("B06", ["B06-%d_CONV2" % i for i in range(1, 8)],
     ["B06-%d_CONV2" % i for i in range(1, 13)]),
    ("B07_1", ["B07-1_POOL2"], ["B07-1A_POOL2", "B07-1B_POOL2"]),
    ("B08", ["B08-%d_FC1" % i for i in range(1, 7)],
     ["B08-%d_FC1" % i for i in range(1, 11)]),
    ("B09", ["B09-%d_FC2" % i for i in range(1, 7)],
     ["B09-%d_FC2" % i for i in range(1, 11)]),
    ("B10", ["B10-%d_ARGMAX" % i for i in range(1, 3)],
     ["B10-%d_ARGMAX" % i for i in range(1, 5)]),
]


def load(board):
    g = "B" + board[1:3]
    c, nets = parse_protel2(os.path.join(SIM_EXPORT, "boards", board + ".txt"))
    bj = os.path.join(ROOT, "tools", g + "_batch", "data", board + "_board.json")
    bc = {x["des"]: x for x in json.load(open(bj, encoding="utf-8"))["comps"]}
    return c, nets, bc


def area(refs, bc):
    t = 0.0
    for r in refs:
        x = bc.get(r)
        if x and x.get("bbox"):
            b = x["bbox"]
            t += (b["maxX"] - b["minX"]) * (b["maxY"] - b["minY"]) * 0.0254 ** 2
    return t


def led_modules(comps, nets):
    """Union refs joined by $-local nets; return list of member lists."""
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
        refs = sorted(set(r for r, p in pins))
        for r in refs[1:]:
            union(refs[0], r)
    g = defaultdict(list)
    for r in comps:
        g[find(r)].append(r)
    return list(g.values())


def split_board(board):
    comps, nets, bc = load(board)
    us = sorted(r for r in comps if r.startswith("U"))
    mods = led_modules(comps, nets)
    # reference -> net membership for low fanout non-power nets
    ref_nets = defaultdict(set)
    net_refs = {}
    for n, pins in nets.items():
        if n in PWR or n.startswith("$"):
            continue
        refs = set(r for r, p in pins)
        net_refs[n] = refs
        for r in refs:
            ref_nets[r].add(n)
    # U-U coupling
    pair = defaultdict(int)
    for n, refs in net_refs.items():
        uu = sorted(r for r in refs if r in us)
        if len(uu) > 8:
            continue
        for i in range(len(uu)):
            for j in range(i + 1, len(uu)):
                pair[(uu[i], uu[j])] += 1
    # seed split: split U set by parttype / ref order into balanced halves
    us_sorted = sorted(us, key=lambda u: (comps[u]["parttype"], u))
    n = len(us_sorted)
    a = set(us_sorted[:n // 2])
    b = set(us_sorted[n // 2:])
    # local search swaps to minimize cut edges while keeping size balance
    for _ in range(4000):
        best = None
        bestgain = 0
        for x in list(a):
            for y in list(b):
                ca = sum(pair.get((x, z), 0) for z in a if z != x)
                cb = sum(pair.get((y, z), 0) for z in b if z != y)
                nx = sum(pair.get((y, z), 0) for z in a if z != x)
                ny = sum(pair.get((x, z), 0) for z in b if z != y)
                gain = (ca + cb) - (nx + ny)
                if gain > bestgain:
                    bestgain, best = gain, (x, y)
        if not best:
            break
        x, y = best
        a.remove(x); a.add(y)
        b.remove(y); b.add(x)
    # bind each LED module to the half owning most of its driving U pins
    modside = {}
    for mem in mods:
        score = [0, 0]
        for r in mem:
            for n in ref_nets.get(r, ()):
                for rp in net_refs[n]:
                    if rp in a:
                        score[0] += 1
                    elif rp in b:
                        score[1] += 1
        modside[tuple(sorted(mem))] = 0 if score[0] >= score[1] else 1
    sets = [set(a), set(b)]
    for mem in mods:
        sets[modside[tuple(sorted(mem))]].update(mem)
    # shared parts (RP, other R/Q/C not in modules) go to side with most nets
    for r in comps:
        if any(r in s for s in sets):
            continue
        sc = [0, 0]
        for n in ref_nets.get(r, ()):
            for rp in net_refs[n]:
                if rp in a: sc[0] += 1
                elif rp in b: sc[1] += 1
        sets[0 if sc[0] >= sc[1] else 1].add(r)
    # connector J goes to both (each new board gets its own header)
    result = []
    for s in sets:
        members = set(s)
        ext = set()
        for n, refs in net_refs.items():
            if not refs & members:
                continue
            if refs - members:
                ext.add(n)
            elif any(r.startswith("J") for r in refs):
                ext.add(n)
        result.append({
            "members": sorted(members),
            "area_mm2": round(area(members, bc), 1),
            "external_nets": sorted(ext), "n_external": len(ext),
        })
    return result


def main():
    summary = {}
    for group, srcs, newnames in JOBS:
        out = {"group": group, "source_boards": srcs, "new_boards": [], "notes": []}
        for src in srcs:
            halves = split_board(src)
            for i, h in enumerate(halves):
                name = newnames[len(out["new_boards"])] \
                    if len(out["new_boards"]) < len(newnames) else src + "-X%d" % i
                out["new_boards"].append(dict(h, name=name, source=src))
        # assign unique names from template when enough, else extend
        for i, nb in enumerate(out["new_boards"]):
            if i < len(newnames):
                nb["name"] = newnames[i]
            else:
                nb["name"] = "%s-X%d" % (srcs[0], i - len(newnames) + 1)
        over = [nb["name"] for nb in out["new_boards"]
                if nb["area_mm2"] > AREA_LIMIT or nb["n_external"] > PIN_LIMIT]
        out["over_budget"] = over
        path = os.path.join(PART, group + "_partition.json")
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("%-8s new=%d areas=%s ext=%s over=%s" % (
            group, len(out["new_boards"]),
            [n["area_mm2"] for n in out["new_boards"]],
            [n["n_external"] for n in out["new_boards"]], over))
        summary[group] = out
    return summary


if __name__ == "__main__":
    main()
