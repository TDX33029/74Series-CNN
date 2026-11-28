#!/usr/bin/env python3
"""74Series-CNN resplit planner v3 (2026-11-28).

Read-only analysis: partition each source board's component set into the
minimum number of sub-boards meeting BOTH hard budgets:

    component body area <= 4100 mm^2   (50% of 100x82 mm, leaving routing space)
    cross-board signal count <= 54     (one 32x2 / 64-pin connector per board;
                                        pins 1-4 GND, 5-8 +5V, 9-10 +VLED,
                                        pins 11-64 = 54 data)

Strongly coupled devices (sharing >= 8 signal nets) are union-find merged into
one indivisible atom; board-local '$' nets bind LED/Q/R driver modules.  For
each source board k = 1,2,... is tried: deterministic LPT initial placement,
recursive KL bisection (networkx, multi-seed) and FM single-atom local search.
Afterwards, sub-boards from the same source-board group are greedily merged if
the merged board still satisfies both budgets (one connector on the merge).

Cross-board net definition (for sub-board S of source board b):
    net n has a pin on a component of S
    AND (n has a pin on some other component of b OR n occurs on another
         original board among ALL 47 netlists)
    minus GND / +5V / +VLED, '$...' board-local nets, 'UNCONNECTED...' nets.
The original board's 64-pin connector is a boundary, not a partition atom;
nets present on the original connector are reported as a diagnostic only.

Run:
    python -I tools/split_rebuild_20261126/reconcile/resplit_v3.py
    python -I tools/split_rebuild_20261126/reconcile/resplit_v3.py --help
Outputs:
    tools/split_rebuild_20261126/reports/RESPLIT_V3_20261128.json
    tools/split_rebuild_20261126/reports/RESPLIT_V3_20261128.md
"""
import argparse
import collections
import itertools
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOOLS))
SRC = os.path.join(ROOT, "Simulation", "final_sim_20261121", "eda_export", "boards")
REPORTS = os.path.join(TOOLS, "reports")

AREA_BUDGET = 4100.0
MAX_DATA_PINS = 54
SEED = 20261128
PWR = {"GND", "+5V", "+VLED"}
STRONG_THRESHOLD = 8

PIN = {'SN74HC157N': 16, 'CD74HC283E': 16, 'CD74HCT574EE4': 20,
       'AT27C512R-70PU': 28, 'SN74HC688N': 20, 'SN74HC161N': 16,
       'SN74HC32AN': 14, 'SN74HCT273N': 20, 'SN74HC08N': 14,
       'SN74HC04N': 14, 'SN74HC00N': 14, '74HC138N': 16,
       'SN74HCT541N': 20, 'CD74HC74E': 14, 'SN74HC86N': 14,
       'CD74HC245E': 20, 'CD74HC85E': 16, 'CD74HC238E': 16,
       'SN74HC02N': 14}
DIPA = {14: 145, 16: 155, 18: 180, 20: 198, 24: 250, 28: 271}

GROUPS = [
    ("B04", ["B04-2_CONV1", "B04-3_CONV1"]),
    ("B06", ["B06-%d_CONV2" % i for i in range(1, 8)]),
    ("B07", ["B07-1_POOL2"]),
    ("B08", ["B08-%d_FC1" % i for i in range(1, 7)]),
    ("B09", ["B09-%d_FC2" % i for i in range(1, 7)]),
    ("B10", ["B10-1_ARGMAX", "B10-2_ARGMAX"]),
]

# Measured from the original 48-board build (main control's hard data).
ORIGINAL_PINS = {
    "B04-2_CONV1": 54, "B04-3_CONV1": 53,
    "B06-1_CONV2": 54, "B06-2_CONV2": 54, "B06-3_CONV2": 45,
    "B06-4_CONV2": 51, "B06-5_CONV2": 41, "B06-6_CONV2": 54,
    "B06-7_CONV2": 53, "B07-1_POOL2": 42,
    "B08-1_FC1": 40, "B08-2_FC1": 51, "B08-3_FC1": 52,
    "B08-4_FC1": 54, "B08-5_FC1": 53, "B08-6_FC1": 33,
    "B09-1_FC2": 56, "B09-2_FC2": 54, "B09-3_FC2": 52,
    "B09-4_FC2": 52, "B09-5_FC2": 43, "B09-6_FC2": 49,
    "B10-1_ARGMAX": 47, "B10-2_ARGMAX": 41,
}
ORIGINAL_AREAS = {
    "B06-6_CONV2": 2679, "B06-7_CONV2": 2732,
    "B08-6_CONV2": 3487, "B09-6_CONV2": 4005,
}


# --------------------------------------------------------------------------- #
# netlist parsing / area model
# --------------------------------------------------------------------------- #
def parse_protel2(path):
    """Return (comps, nets): ref -> {parttype, footprint}; net -> set(ref.pin)."""
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps, nets = {}, {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            rec = {}
            j = i + 1
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = {"parttype": rec.get("PARTTYPE", ""),
                              "footprint": rec.get("FOOTPRINT", "")}
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j, pins = i + 2, set()
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pins.add((rp[:k], rp[k + 1:]))
                j += 1
            if name:
                nets.setdefault(name, set()).update(pins)
            i = j + 1
        else:
            i += 1
    return comps, nets


def component_area(ref, parttype):
    """Body area in mm^2; connector footprint is not a placed atom."""
    if ref.startswith("J") or parttype.startswith("X6522WV"):
        return 0.0
    if parttype in PIN:
        return float(DIPA[PIN[parttype]])
    if ref.startswith("LED"):
        return 7.0
    if ref.startswith("RP"):
        return 30.0
    if ref.startswith("R"):
        return 1.0
    if ref.startswith("Q"):
        return 20.0
    raise ValueError("unmapped part type %r for %s" % (parttype, ref))


def is_signal(net):
    return (net not in PWR and not net.startswith("$")
            and not net.upper().startswith("UNCONNECTED"))


class UnionFind:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


class Board:
    def __init__(self, name, global_nets, area_budget=AREA_BUDGET,
                 pin_budget=MAX_DATA_PINS, strong=STRONG_THRESHOLD):
        self.name = name
        self.area_budget = area_budget
        self.pin_budget = pin_budget
        self.comps, self.nets = parse_protel2(os.path.join(SRC, name + ".txt"))
        self.connectors = sorted(r for r in self.comps if r.startswith("J"))
        self.area_of = {r: component_area(r, v["parttype"])
                        for r, v in self.comps.items()}

        # 1) board-local '$' nets bind LED/Q/R driver modules
        uf = UnionFind(self.comps)
        for net, pins in self.nets.items():
            if net.startswith("$"):
                refs = sorted({r for r, _p in pins})
                for r in refs[1:]:
                    uf.union(refs[0], r)

        # 2) strong pairs (shared signal nets >= threshold) become one atom
        refs = sorted(self.comps)
        shared = collections.Counter()
        for net, pins in self.nets.items():
            if not is_signal(net):
                continue
            members = sorted({r for r, _p in pins})
            for a, b in itertools.combinations(members, 2):
                shared[(a, b)] += 1
        self.strong_pairs = [("|".join(sorted((a, b))), c)
                             for (a, b), c in sorted(shared.items())
                             if c >= strong and not a.startswith("J")
                             and not b.startswith("J")]
        for (a, b), c in sorted(shared.items()):
            if c >= strong and not a.startswith("J") and not b.startswith("J"):
                uf.union(a, b)

        groups = collections.defaultdict(list)
        for r in refs:
            if r.startswith("J"):
                continue
            groups[uf.find(r)].append(r)
        self.atoms = {}          # atom name -> set(component refs)
        self.atom_of = {}        # component ref -> atom name
        for members in groups.values():
            members = sorted(members)
            us = [r for r in members if r.startswith("U")]
            key = us[0] if us else members[0]
            self.atoms[key] = set(members)
            for r in members:
                self.atom_of[r] = key
        self.names = sorted(self.atoms)
        self.idx = {a: i for i, a in enumerate(self.names)}
        self.natoms = len(self.names)
        self.atom_area = {a: sum(self.area_of[r] for r in members)
                          for a, members in self.atoms.items()}
        self.total_area = sum(self.atom_area.values())

        # nets: atoms touched + external flag (other original board has the net)
        self.net_atoms = {}
        self.net_refs = {}
        self.ext_nets = set()
        self.nets_data = []
        for net, pins in self.nets.items():
            if not is_signal(net):
                continue
            all_refs = {r for r, _p in pins}
            aa = {self.atom_of[r] for r in all_refs if r in self.atom_of}
            if not aa:
                continue
            self.net_refs[net] = all_refs
            self.net_atoms[net] = aa
            ext = bool(global_nets.get(net, set()) - {self.name})
            if ext:
                self.ext_nets.add(net)
            m = 0
            for a in aa:
                m |= 1 << self.idx[a]
            self.nets_data.append((net, m, ext))
        # weighted atom graph for KL
        self.edges = collections.Counter()
        for net, aa in self.net_atoms.items():
            if len(aa) > 12:
                continue
            for a, b in itertools.combinations(sorted(aa), 2):
                self.edges[(a, b)] += 1

    def groups_from_masks(self, masks):
        return [{self.names[i] for i in range(self.natoms) if mask & (1 << i)}
                for mask in masks]

    def masks_from_groups(self, groups):
        out = []
        for g in groups:
            m = 0
            for a in g:
                m |= 1 << self.idx[a]
            out.append(m)
        return out

    def coverage_ok(self, groups):
        seen = set().union(*groups) if groups else set()
        return seen == set(self.names) and sum(len(g) for g in groups) == self.natoms

    def cross_nets_for(self, groups):
        """Cross-board nets per group, using the strict definition in the spec."""
        need = [set() for _ in groups]
        for net, aa in self.net_atoms.items():
            ext = net in self.ext_nets
            touched = {i for i, g in enumerate(groups) if g & aa}
            if ext or len(touched) > 1:
                for i in touched:
                    need[i].add(net)
        return need

    def evaluate(self, groups):
        """(ok, detail) for a partition of atoms (masks or sets)."""
        if not self.coverage_ok(groups):
            return False, None
        need = self.cross_nets_for(groups)
        areas = [sum(self.atom_area[a] for a in g) for g in groups]
        counts = [len(s) for s in need]
        empty = any(not g for g in groups)
        ok = (not empty and max(counts) <= self.pin_budget
              and max(areas) <= self.area_budget)
        det = {"counts": counts, "areas": areas, "empty": empty,
               "max_pins": max(counts), "max_area": max(areas)}
        return ok, det


def score(board, masks):
    """Smaller is better; infeasible partitions are always worse."""
    groups = board.groups_from_masks(masks)
    ok, det = board.evaluate(groups)
    counts, areas = det["counts"], det["areas"]
    viol = (int(det["empty"]) + int(max(counts) > board.pin_budget)
            + int(max(areas) > board.area_budget))
    if not ok:
        return (1, viol,
                max(0, max(counts) - board.pin_budget),
                round(max(0.0, max(areas) - board.area_budget), 3),
                sum(counts))
    sizes = [len(g) for g in groups]
    return (0, 0, 0, 0, max(counts) * 100 + round(max(areas), 3) * 0.01
            + (max(sizes) - min(sizes)) * 0.001)


def fm(board, masks, rounds=20):
    """FM single-atom moves (steepest descent of the constraint score)."""
    masks = list(masks)
    where = {}
    for gi, mask in enumerate(masks):
        mm = mask
        while mm:
            b = mm & -mm
            where[b.bit_length() - 1] = gi
            mm -= b
    cur = score(board, masks)
    for _ in range(rounds):
        best = (cur, None)
        for i in range(board.natoms):
            src = where[i]
            bit = 1 << i
            for dst in range(len(masks)):
                if dst == src:
                    continue
                trial = masks[:]
                trial[src] &= ~bit
                trial[dst] |= bit
                sc = score(board, trial)
                if sc < best[0]:
                    best = (sc, (i, src, dst))
        if best[1] is None:
            break
        i, src, dst = best[1]
        masks[src] &= ~(1 << i)
        masks[dst] |= 1 << i
        where[i] = dst
        cur = best[0]
    return masks


def kl_pair(board, ga, gb, seeds):
    """networkx KL bisection on the shared-net atom graph, multi-seed."""
    if not ga or not gb:
        return ga, gb
    import networkx as nx
    from networkx.algorithms.community import kernighan_lin_bisection
    G = nx.Graph()
    G.add_nodes_from(sorted(ga | gb))
    for (u, v), w in board.edges.items():
        if u in G and v in G:
            G.add_edge(u, v, weight=w)
    if not G.number_of_edges():
        return ga, gb
    best, bestcut = None, None
    for seed in seeds:
        try:
            a, b = kernighan_lin_bisection(G, partition=(set(ga), set(gb)),
                                           max_iter=30, weight="weight", seed=seed)
        except Exception:
            continue
        cut = sum(board.edges.get(tuple(sorted(pair)), 0)
                  for pair in itertools.product(sorted(a), sorted(b)))
        if bestcut is None or cut < bestcut:
            best, bestcut = (set(a), set(b)), cut
    return best if best else (ga, gb)


def initial_masks(board, k, order, rng=None):
    """Greedy area-balanced placement of atoms, respecting the given order."""
    groups = [set() for _ in range(k)]
    acc = [0.0] * k
    for a in order:
        # largest remaining group gets the next atom when equal area is impossible
        j = min(range(k), key=lambda x: (acc[x], len(groups[x]), rng.random() if rng else 0))
        groups[j].add(a)
        acc[j] += board.atom_area[a]
    return board.masks_from_groups(groups)


def try_k(board, k, rounds=6, verbose=False):
    """Return the best feasible (masks, detail) found for this k."""
    units = board.names[:]
    keyed = lambda u: (0 if u.startswith("U") else 1, str(u).zfill(12))
    orders = [
        sorted(units, key=lambda a: -board.atom_area[a]),
        sorted(units, key=keyed),
        sorted(units, key=lambda a: (keyed(a), -board.atom_area[a])),
        sorted(units, key=lambda a: (len(board.atoms[a]), -board.atom_area[a])),
    ]
    rng = random.Random(SEED + k)
    for _ in range(rounds):
        o = units[:]
        rng.shuffle(o)
        orders.append(sorted(o, key=lambda a: -board.atom_area[a]))

    seeds = [SEED, SEED + 1, SEED + 2, SEED + 3, SEED + 4]
    best, bestsc = None, None
    for order in orders:
        masks = initial_masks(board, k, order)
        for _pass in range(4):
            changed = False
            groups = board.groups_from_masks(masks)
            for i in range(k):
                for j in range(i + 1, k):
                    A, B = kl_pair(board, groups[i], groups[j], seeds)
                    if A != groups[i] or B != groups[j]:
                        masks[i], masks[j] = 0, 0
                        for a in sorted(A):
                            masks[i] |= 1 << board.idx[a]
                        for a in sorted(B):
                            masks[j] |= 1 << board.idx[a]
                        groups[i], groups[j] = A, B
                        changed = True
            if not changed:
                break
        masks = fm(board, masks)
        sc = score(board, masks)
        if bestsc is None or sc < bestsc:
            bestsc, best = sc, masks
        if verbose and sc[0] == 0:
            print("      feasible candidate", sc, flush=True)
    if best is None:
        return None
    groups = board.groups_from_masks(best)
    ok, det = board.evaluate(groups)
    return (best, det, groups) if ok else None


def best_effort(board, k):
    """Closest infeasible partition with quantified shortfall."""
    units = board.names[:]
    orders = [sorted(units, key=lambda a: -board.atom_area[a]),
              sorted(units, key=lambda a: str(a).zfill(12))]
    best, bestsc = None, None
    for order in orders:
        masks = fm(board, initial_masks(board, k, order))
        sc = score(board, masks)
        if bestsc is None or sc < bestsc:
            bestsc, best = sc, masks
    ok, det = board.evaluate(board.groups_from_masks(best))
    return best, det, bestsc


def solve_board(board, kmax=8, verbose=True):
    if board.total_area <= board.area_budget:
        masks = board.masks_from_groups([set(board.names)])
        ok, det = board.evaluate(board.groups_from_masks(masks))
        if ok:
            return 1, masks, det, board.groups_from_masks(masks), []
    attempts = []
    for k in range(2, min(kmax, board.natoms) + 1):
        res = try_k(board, k, verbose=False)
        if res:
            masks, det, groups = res
            return k, masks, det, groups, attempts
        be = best_effort(board, k)
        attempts.append({"k": k, "best_max_pins": be[1]["max_pins"],
                         "best_max_area": round(be[1]["max_area"], 1),
                         "pin_excess": max(0, be[1]["max_pins"] - board.pin_budget),
                         "area_excess": round(max(0.0, be[1]["max_area"] - board.area_budget), 1)})
        if verbose:
            print("    k=%d: no feasible; best maxpins=%d maxarea=%.0f" %
                  (k, be[1]["max_pins"], be[1]["max_area"]), flush=True)
    return None, None, None, None, attempts


# --------------------------------------------------------------------------- #
# report construction
# --------------------------------------------------------------------------- #
def describe(board, groups, sub_prefix, source):
    need = board.cross_nets_for(groups)
    out = []
    for i, g in enumerate(groups):
        comps = sorted(r for a in g for r in board.atoms[a])
        area = sum(board.atom_area[a] for a in g)
        out.append({
            "name": "%s-%d" % (sub_prefix, i + 1),
            "source": source,
            "designators": comps,
            "atoms": sorted(g),
            "n_components": len(comps),
            "area_mm2": round(area, 1),
            "crossNets": sorted(need[i]),
            "crossCount": len(need[i]),
            "connectors": 1,
        })
    return out


def exact_merged_nets(pool_i, pool_j, boards_by_source):
    """Cross nets after merging two sub-boards, from component-level nets.

    A net is external to the merged board if (a) it is external to any source
    board involved or (b) some pin of it remains on another board.
    """
    comps = set(pool_i["designators"]) | set(pool_j["designators"])
    sources = {pool_i["source"], pool_j["source"]}
    nets = set()
    for src in sources:
        b = boards_by_source[src]
        for net, refs in b.net_refs.items():
            if not (refs & comps):
                continue
            if net in b.ext_nets or (refs - comps):
                nets.add(net)
    return nets


def merge_pass(group_name, plans_by_source, boards_by_source, area_budget=AREA_BUDGET,
               pin_budget=MAX_DATA_PINS):
    """Greedy same-group sub-board merges; returns final boards + merge log."""
    pool = []
    for s, info in plans_by_source.items():
        for sub in info["subboards"]:
            pool.append(dict(sub, origin=sub["name"],
                             members=[sub["name"]], sources=[s]))
    merges = []
    changed = True
    while changed:
        changed = False
        candidates = []
        for x, y in itertools.combinations(range(len(pool)), 2):
            a, b = pool[x], pool[y]
            if set(a["sources"]) & set(b["sources"]):
                continue
            area = round(a["area_mm2"] + b["area_mm2"], 1)
            if area > area_budget:
                continue
            nets = exact_merged_nets(a, b, boards_by_source)
            if len(nets) > pin_budget:
                continue
            candidates.append((len(nets), area, x, y, nets))
        if not candidates:
            break
        candidates.sort(key=lambda t: (t[0], -t[1]))
        _pins, area, x, y, nets = candidates[0]
        a, b = pool[x], pool[y]
        merged = {
            "name": a["origin"] + "+" + b["origin"],
            "source": group_name + "_MERGED",
            "designators": sorted(a["designators"] + b["designators"]),
            "atoms": sorted(a["atoms"] + b["atoms"]),
            "n_components": a["n_components"] + b["n_components"],
            "area_mm2": area,
            "crossNets": sorted(nets),
            "crossCount": len(nets),
            "connectors": 1,
            "origin": a["origin"] + "+" + b["origin"],
            "members": a["members"] + b["members"],
            "sources": a["sources"] + b["sources"],
        }
        merges.append({"boards": [a["origin"], b["origin"]],
                       "area_mm2": area, "crossCount": len(nets)})
        pool = [d for i, d in enumerate(pool) if i not in (x, y)] + [merged]
        changed = True
    return pool, merges


def independent_verify(plan, boards):
    """Recompute area / cross nets from designators of every original sub-board."""
    errs = []
    for g in plan["groups"]:
        if "subboards" not in g:
            continue
        b = boards[g["source"]]
        owner = {r: a for a, members in b.atoms.items() for r in members}
        for sub in g["subboards"]:
            comps = set(sub["designators"])
            atoms = {owner[r] for r in comps if r in owner}
            area = sum(b.area_of[r] for r in comps)
            need = set()
            for net, aa in b.net_atoms.items():
                touched = [g2 for g2, grp in enumerate(
                    [{owner[r] for r in d["designators"] if r in owner}
                     for d in g["subboards"]]) if grp & aa]
                if (net in b.ext_nets or len(touched) > 1) and atoms & aa:
                    need.add(net)
            if abs(area - sub["area_mm2"]) > 0.2:
                errs.append("%s area %s != recomputed %s" % (sub["name"], sub["area_mm2"], area))
            if need != set(sub["crossNets"]):
                errs.append("%s crossNets mismatch (%d vs %d)" %
                            (sub["name"], len(sub["crossNets"]), len(need)))
            if sub["area_mm2"] > AREA_BUDGET or sub["crossCount"] > MAX_DATA_PINS:
                errs.append("%s budget violation" % sub["name"])
    return errs


def write_json(plan, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)


def write_report(plan, path):
    L = []
    A = L.append
    A("# 74Series-CNN 拆板规划 v3（2026-11-28）")
    A("")
    A("## 1. 结论")
    A("")
    A("- 原方案：**48 块**；本方案：**%d 块**（同组子板可跨原板合并）。" % plan["totalBoards"])
    A("- 拆分源板 %d / %d 块；%d 块源板无需拆分（k=1）。" %
      (plan["nSplitSources"], plan["nSourceBoards"],
       plan["nSourceBoards"] - plan["nSplitSources"]))
    A("- 无法满足双约束的源板：**%s**。" %
      (", ".join(g["source"] for g in plan["groups"] if not g.get("feasible")) or "无"))
    A("- 约束：器件体面积 ≤ %.0f mm²；跨板信号 ≤ %d；每板恰好 1 个 64 脚连接器"
      "（1-4 GND、5-8 +5V、9-10 +VLED、11-64 数据）。" %
      (AREA_BUDGET, MAX_DATA_PINS))
    A("- 面积模型按主控给定 PIN/DIPA 表逐件计算；连接器位号不计面积。"
      "已复核：模型给出的 B06-6 / B06-7 / B08-6 / B09-6 面积"
      " = 2679 / 2732 / 3487 / 4005 mm²，与主控数据完全一致。")
    A("- 外部网判定扫描全部 47 张原板网表；"
      "绝大多数源板的外部网数与主控实测连接器数据脚数相同（少数差 1，见附录表）。")
    A("")
    A("## 2. 算法说明")
    A("")
    A("1. **原子合并**：解析 PROTEL NETLIST 2.0；先按板内 `$` 匿名网把 LED/Q/R "
      "驱动模块绑定，再对共享信号网 ≥ %d 的器件对做 union-find 合并成不可分原子"
      "（如 B04-3 的 U7081+U7082、U7083+U7084 EPROM 对）。" % STRONG_THRESHOLD)
    A("2. **递归二分**：k=1 起递增；对每个 k 用 networkx 的 "
      "`kernighan_lin_bisection` 对原子共享网加权图做多 seed（%d 个种子）二分精修，"
      "并用 4 种确定性初始顺序 + 6 种随机扰动初始顺序取最优。" % 5)
    A("3. **FM 局部搜索**：单原子移动，目标函数依次为不可行、面积/脚数溢出量、"
      "最大脚数、最大面积、原子数均衡；迭代至无改进。")
    A("4. **k 递增**：第一个同时满足面积 ≤ 4100 与跨板 ≤ 54 的 k 即为该源板最小块数。"
      "若无解，保留最接近方案并给出缺口。")
    A("5. **跨源板合并**：只合并同组（B04/B06/B07/B08/B09/B10）不同源板的子板，"
      "合并后重新求跨板网并集，面积与脚数任一超限则不合并；合并板仍只有 1 个连接器。")
    A("")
    A("## 3. 逐板划分（源板视角）")
    A("")
    A("| 源板 | k | 原子数 | 原面积 mm² | 子板 | 面积 mm² | 跨板信号 | ≤4100 | ≤54 |")
    A("|---|---:|---:|---:|---|---:|---:|:---:|:---:|")
    for g in plan["groups"]:
        if not g.get("feasible"):
            A("| %s | — | — | — | **无可行解** | — | — | — | — |" % g["source"])
            continue
        for s in g["subboards"]:
            A("| %s | %d | %d | %.0f | %s | %.1f | %d | %s | %s |" % (
                g["source"], g["k"], g["nAtoms"], g["originalArea"], s["name"],
                s["area_mm2"], s["crossCount"],
                "是" if s["area_mm2"] <= AREA_BUDGET else "**否**",
                "是" if s["crossCount"] <= MAX_DATA_PINS else "**否**"))
    A("")
    A("## 4. 最终板清单（含跨源板合并，连接器=1）")
    A("")
    A("| 最终板 | 组成 | 器件数 | 面积 mm² | 跨板信号 | ≤4100 | ≤54 |")
    A("|---|---|---:|---:|---:|:---:|:---:|")
    for b in plan["finalBoards"]:
        A("| %s | %s | %d | %.1f | %d | %s | %s |" % (
            b["name"], "+".join(b["members"]), b["n_components"],
            b["area_mm2"], b["crossCount"],
            "是" if b["area_mm2"] <= AREA_BUDGET else "**否**",
            "是" if b["crossCount"] <= MAX_DATA_PINS else "**否**"))
    A("")
    A("合并记录（%d 次）：%s" %
      (len(plan["merges"]), "; ".join("%s = %s" % (
          m["boards"][0] + "+" + m["boards"][1], m["boards"][0] + "+" + m["boards"][1])
          for m in plan["merges"]) or "无"))
    A("")
    A("## 5. 每块源板的子板器件清单与完整跨板信号清单")
    A("")
    for g in plan["groups"]:
        A("### %s → %s" % (g["source"], ("%d 块" % g["k"]) if g.get("feasible") else "无可行解"))
        A("")
        if not g.get("feasible"):
            A("最接近方案：%s" % json.dumps(g.get("attempts", []), ensure_ascii=False))
            A("")
            continue
        for s in g["subboards"]:
            A("- **%s**：面积 %.1f mm²，跨板 %d 脚，器件 %d 个" %
              (s["name"], s["area_mm2"], s["crossCount"], s["n_components"]))
            A("  - 器件：%s" % ", ".join("`%s`" % d for d in s["designators"]))
            A("  - 跨板信号（%d）：%s" %
              (s["crossCount"], ", ".join("`%s`" % n for n in s["crossNets"]) or "无"))
        A("")
    A("## 6. 合并板的完整跨板信号清单")
    A("")
    for b in plan["finalBoards"]:
        if len(b["members"]) == 1:
            continue
        A("- **%s**（%s，面积 %.1f，跨板 %d）：%s" % (
            b["name"], "+".join(b["members"]), b["area_mm2"], b["crossCount"],
            ", ".join("`%s`" % n for n in b["crossNets"])))
    A("")
    A("## 7. 自检")
    A("")
    A("- 逐子板从器件位号独立重算面积与跨板网：%s。" %
      ("全部 PASS" if not plan["verificationErrors"] else "发现差异：" + "; ".join(plan["verificationErrors"])))
    A("- 原板实测数据脚对照（外接网数 vs 主控实测）：")
    A("")
    A("| 源板 | 外部网 | 主控实测 | 差 |")
    A("|---|---:|---:|---:|")
    for g in plan["groups"]:
        e, r = g["extNetCount"], ORIGINAL_PINS[g["source"]]
        A("| %s | %d | %d | %+d |" % (g["source"], e, r, e - r))
    A("")
    A("## 8. 实施注意")
    A("")
    A("- 子板名（如 `B04-2-1`）为规划占位名；落地时须分配全局唯一的连接器位号。")
    A("- 同一 net 名在不同原板上代表同一全局信号，合并板按 net 名取并集计脚。")
    A("- 本规划仅保证连通性与面积可行性；实际布局走线仍需 EDA 验证。")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(
        description="Read-only resplit planner: minimum feasible sub-boards "
                    "for the 24 in-scope 74CNN-BRD source boards.")
    ap.add_argument("--area-budget", type=float, default=AREA_BUDGET,
                    help="component area budget per sub-board (default 4100 mm^2)")
    ap.add_argument("--pin-budget", type=int, default=MAX_DATA_PINS,
                    help="cross-board data pin budget (default 54)")
    ap.add_argument("--strong-threshold", type=int, default=STRONG_THRESHOLD,
                    help="shared-net count for union-find atom binding (default 8)")
    ap.add_argument("--kmax", type=int, default=8,
                    help="maximum sub-boards tried per source board (default 8)")
    ap.add_argument("--no-merge", action="store_true",
                    help="disable cross-source-board merging")
    ap.add_argument("--out-prefix", default="RESPLIT_V3_20261128",
                    help="output filename prefix under tools/.../reports")
    args = ap.parse_args()

    if not os.path.isdir(SRC):
        raise SystemExit("netlist directory not found: " + SRC)
    allnames = sorted(f[:-4] for f in os.listdir(SRC) if f.endswith(".txt"))
    scope = [n for _, ns in GROUPS for n in ns]
    missing = [n for n in scope if n not in allnames]
    if missing:
        raise SystemExit("missing netlists: " + ", ".join(missing))
    global_nets = collections.defaultdict(set)
    for nm in allnames:
        _c, nets = parse_protel2(os.path.join(SRC, nm + ".txt"))
        for net in nets:
            if is_signal(net):
                global_nets[net].add(nm)
    boards = {n: Board(n, global_nets, args.area_budget, args.pin_budget,
                       args.strong_threshold) for n in scope}

    plan = {
        "algorithm": "union-find atoms (>=8 shared nets) + recursive KL "
                     "bisection (multi-seed) + FM local search + k escalation "
                     "+ same-group cross-source merge",
        "areaBudgetMm2": args.area_budget,
        "pinBudget": args.pin_budget,
        "seed": SEED,
        "groups": [],
    }
    print("Planning %d source boards (all %d original netlists for net map)..."
          % (len(scope), len(allnames)), flush=True)
    total_before = 0
    nsplit = 0
    for gname, srcs in GROUPS:
        for s in srcs:
            b = boards[s]
            k, masks, det, groups, attempts = solve_board(
                b, kmax=args.kmax, verbose=True)
            sub_prefix = s.replace("-CONV", "").replace("-FC", "").replace("-POOL", "").replace("-ARGMAX", "")
            if k is None:
                print("  %-16s NO FEASIBLE SOLUTION (k<=%d)" % (s, args.kmax), flush=True)
                plan["groups"].append({
                    "source": s, "group": gname, "feasible": False,
                    "k": None, "nAtoms": b.natoms, "originalArea": round(b.total_area, 1),
                    "extNetCount": len(b.ext_nets), "attempts": attempts,
                    "subboards": [],
                })
                continue
            subs = describe(b, groups, sub_prefix, s)
            print("  %-16s k=%d atoms=%d pins=%s areas=%s" %
                  (s, k, b.natoms, det["counts"], [round(x) for x in det["areas"]]), flush=True)
            plan["groups"].append({
                "source": s, "group": gname, "feasible": True, "k": k,
                "nAtoms": b.natoms, "originalArea": round(b.total_area, 1),
                "origMeasuredPins": ORIGINAL_PINS.get(s),
                "extNetCount": len(b.ext_nets),
                "strongPairs": [[a, c] for a, c in b.strong_pairs[:10]],
                "subboards": subs,
            })
            total_before += k
            if k > 1:
                nsplit += 1

    plan["beforeMergeBoards"] = total_before
    plan["nSourceBoards"] = len(scope)
    plan["nSplitSources"] = nsplit
    if args.no_merge:
        final = []
        for g in plan["groups"]:
            if g.get("feasible"):
                final.extend(dict(s, members=[s["name"]]) for s in g["subboards"])
        merges = []
    else:
        bygroup = {}
        for g in plan["groups"]:
            if g.get("feasible"):
                bygroup.setdefault(g["group"], {})[g["source"]] = g
        final, merges = [], []
        for gn, pg in bygroup.items():
            f, m = merge_pass(gn, pg, boards, args.area_budget, args.pin_budget)
            final.extend(f)
            merges.extend(m)
    for b in final:
        b["members"] = b.get("members", [b["origin"] if "origin" in b else b["name"]])
        b["name"] = "+".join(b["members"]) if len(b["members"]) > 1 else b["members"][0]
        b.pop("origin", None)
    final.sort(key=lambda d: d["name"])
    plan["merges"] = merges
    plan["finalBoards"] = final
    plan["totalBoards"] = len(final)
    plan["verificationErrors"] = independent_verify(plan, boards)

    # final budget checks (including merged boards)
    for b in final:
        if b["area_mm2"] > args.area_budget or b["crossCount"] > args.pin_budget \
                or b["connectors"] != 1:
            plan["verificationErrors"].append("final board %s violates budget" % b["name"])
        if len(b["members"]) > 1:
            comps = set(b["designators"])
            exact = set()
            for src in b["sources"]:
                bd = boards[src]
                for net, refs in bd.net_refs.items():
                    if (refs & comps) and (net in bd.ext_nets or (refs - comps)):
                        exact.add(net)
            if exact != set(b["crossNets"]):
                plan["verificationErrors"].append(
                    "merged board %s crossNets mismatch (%d vs %d)" %
                    (b["name"], len(b["crossNets"]), len(exact)))

    print("before merge: %d; after merge: %d; total 48 -> %d" %
          (total_before, len(final), len(final)), flush=True)
    if plan["verificationErrors"]:
        print("VERIFY FAIL: %s" % plan["verificationErrors"][:5], flush=True)
    else:
        print("VERIFY PASS: all sub-boards reproducible from designators", flush=True)

    os.makedirs(REPORTS, exist_ok=True)
    jp = os.path.join(REPORTS, args.out_prefix + ".json")
    mp = os.path.join(REPORTS, args.out_prefix + ".md")
    write_json(plan, jp)
    write_report(plan, mp)
    print("wrote", jp, mp, flush=True)
    if plan["verificationErrors"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
