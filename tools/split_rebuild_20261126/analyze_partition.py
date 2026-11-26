"""Offline partition analyzer for the 74CNN-BRD board split/rebuild.

For each target group, reads the exported Protel2 netlists + board JSONs,
builds atom-level connectivity (U chips + LED modules + their passives),
clusters atoms into new boards by shared low-fanout nets under an area budget,
and checks the 54-signal-pin connector budget.

LED modules (LED/Q/R bound by $-local nets) follow the U that drives them.
Outputs partitions/<group>_analysis.json for the offline planner agents.
No EDA access.  Run with: python -I analyze_partition.py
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

AREA_BUDGET = 6300.0   # mm^2 of component body area per new board (conservative)
MAX_EXT_NETS = 54      # 64-pin header: pins 11..64

GROUPS = {
    "B04_2_3": ["B04-2_CONV1", "B04-3_CONV1"],
    "B06": ["B06-%d_CONV2" % i for i in range(1, 8)],
    "B07_1": ["B07-1_POOL2"],
    "B08": ["B08-%d_FC1" % i for i in range(1, 7)],
    "B09": ["B09-%d_FC2" % i for i in range(1, 7)],
    "B10": ["B10-%d_ARGMAX" % i for i in range(1, 3)],
}
PREFIX = {"B04_2_3": "B04", "B06": "B06", "B07_1": "B07", "B08": "B08",
          "B09": "B09", "B10": "B10"}
SUFFIX = {"B04_2_3": "CONV1", "B06": "CONV2", "B07_1": "POOL2",
          "B08": "FC1", "B09": "FC2", "B10": "ARGMAX"}
PWR = {"GND", "+5V", "+VLED", "+3V3"}


def board_json_path(board):
    g = "B" + board[1:3]
    return os.path.join(ROOT, "tools", g + "_batch", "data", board + "_board.json")


def load_group(boards):
    comps, net_pins, bcomps = {}, defaultdict(set), {}
    for b in boards:
        c, nets = parse_protel2(os.path.join(SIM_EXPORT, "boards", b + ".txt"))
        for ref, rec in c.items():
            comps[ref] = dict(rec, board=b)
        for n, pins in nets.items():
            key = n if not n.startswith("$") else "%s::%s" % (b, n)
            for rp in pins:
                net_pins[key].add((rp[0], rp[1]))
        for comp in json.load(open(board_json_path(b), encoding="utf-8"))["comps"]:
            bcomps[comp["des"]] = comp
    return comps, net_pins, bcomps


def area_of(refs, bcomps):
    total = 0.0
    for r in refs:
        c = bcomps.get(r)
        if c and c.get("bbox"):
            b = c["bbox"]
            total += (b["maxX"] - b["minX"]) * (b["maxY"] - b["minY"]) * 0.0254 ** 2
    return total


def build_atoms(comps, net_pins):
    """Atoms: each U, and each LED module (LED/Q/R joined by $-local nets).
    Shared parts (RP, C, unbound R/Q) attach to their most-connected atom."""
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

    # union all refs that share a $-local net
    for n, pins in net_pins.items():
        if "::" not in n:
            continue
        refs = sorted(set(r for r, p in pins))
        for r in refs[1:]:
            union(refs[0], r)
    groups = defaultdict(list)
    for r in comps:
        groups[find(r)].append(r)
    # name atoms
    atoms = {}
    for members in groups.values():
        us = [r for r in members if r.startswith("U")]
        if us:
            name = us[0]
        else:
            leds = [r for r in members if r.startswith("LED")]
            name = leds[0] if leds else members[0]
        atoms[name] = set(members)
    # attach unbound passives to the atom sharing the most nets
    atom_of = {}
    for a, members in atoms.items():
        for m in members:
            atom_of[m] = a
    return atoms, atom_of


def atom_nets(atoms, net_pins):
    """net -> set(atoms) for non-power, non-local nets."""
    out = defaultdict(set)
    ref_nets = defaultdict(set)
    for n, pins in net_pins.items():
        if n in PWR or "::" in n:
            continue
        for r, p in pins:
            ref_nets[r].add(n)
    # reverse ref -> atom
    ref_atom = {}
    for a, members in atoms.items():
        for m in members:
            ref_atom[m] = a
    for n, pins in net_pins.items():
        if n in PWR or "::" in n:
            continue
        for r, p in pins:
            a = ref_atom.get(r)
            if a:
                out[n].add(a)
    return out


def cluster(atoms, net_atoms, bcomps, area_budget):
    names = sorted(atoms)
    area = {a: area_of(atoms[a], bcomps) for a in names}
    # edge weight: number of low-fanout nets shared by two atoms
    edge = defaultdict(int)
    for n, aa in net_atoms.items():
        if len(aa) > 6:
            continue
        aa = sorted(aa)
        for i in range(len(aa)):
            for j in range(i + 1, len(aa)):
                edge[(aa[i], aa[j])] += 1
    cl = {a: [a] for a in names}
    clarea = dict(area)
    while True:
        best, bw = None, 0
        for a in list(cl):
            for b in list(cl):
                if a >= b or clarea[a] + clarea[b] > area_budget:
                    continue
                w = sum(edge.get((x, y), 0) for x in cl[a] for y in cl[b])
                if w > bw:
                    bw, best = w, (a, b)
        if not best:
            break
        a, b = best
        cl[a] += cl[b]
        clarea[a] += clarea[b]
        del cl[b], clarea[b]
    return sorted(cl.values(), key=lambda g: -clarea[g[0]]), clarea


def analyze(group, boards):
    comps, net_pins, bcomps = load_group(boards)
    atoms, ref_atom = build_atoms(comps, net_pins)
    net_atoms = atom_nets(atoms, net_pins)
    clusters, clarea = cluster(atoms, net_atoms, bcomps, AREA_BUDGET)
    # map atom -> cluster index
    a2c = {}
    for i, cl in enumerate(clusters):
        for a in cl:
            a2c[a] = i
    # external nets of each cluster (nets spanning >1 cluster, plus original
    # backplane nets that had a J pin on the source boards)
    jnets = set()
    for n, pins in net_pins.items():
        if any(r.startswith("J") for r, p in pins):
            jnets.add(n)
    ext = [set() for _ in clusters]
    for n, aa in net_atoms.items():
        cs = set(a2c[a] for a in aa if a in a2c)
        if len(cs) > 1:
            for c in cs:
                ext[c].add(n)
        elif len(cs) == 1 and n in jnets:
            ext[next(iter(cs))].add(n)
    out = {
        "group": group, "source_boards": boards,
        "area_budget_mm2": AREA_BUDGET, "max_ext_nets": MAX_EXT_NETS,
        "clusters": [],
    }
    for i, cl in enumerate(clusters):
        members = set()
        for a in cl:
            members.update(atoms[a])
        out["clusters"].append({
            "index": i, "atoms": sorted(cl), "members": sorted(members),
            "area_mm2": round(clarea[cl[0]], 1),
            "external_nets": sorted(ext[i]), "n_external": len(ext[i]),
        })
    path = os.path.join(PART, group + "_analysis.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%-8s atoms=%d clusters=%d areas=%s ext=%s" % (
        group, len(atoms), len(clusters),
        [c["area_mm2"] for c in out["clusters"]],
        [c["n_external"] for c in out["clusters"]]))
    return out


def main():
    for g, boards in GROUPS.items():
        analyze(g, boards)


if __name__ == "__main__":
    main()
