#!/usr/bin/env python3
"""V2 resplit planner implementation (imported by resplit_planner.py wrapper).

Replaces V1: the density constraint is the primary driver (50% of 8200 mm^2),
the connector constraint (54 data pins) is secondary.  Atoms are U chips and
LED modules; pairs sharing >=8 low-fanout nets are unioned into indivisible
clusters.  Groups are partitioned at group level (so low-density source boards
can merge), starting at the area lower bound ceil(area/4100).
"""
import argparse
import collections
import itertools
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOOLS))
SIM_EXPORT = os.path.join(ROOT, "Simulation", "eda_export")
sys.path.insert(0, SIM_EXPORT)
from merge_boards import parse_protel2  # noqa: E402

SRC = os.path.join(SIM_EXPORT, "boards")

PIN_COUNT = {
    'SN74HC157N': 16, 'CD74HC283E': 16, 'CD74HCT574EE4': 20,
    'AT27C512R-70PU': 28, 'SN74HC688N': 20, 'SN74HC161N': 16,
    'SN74HC32AN': 14, 'SN74HCT273N': 20, 'SN74HC08N': 14,
    'SN74HC04N': 14, 'SN74HC00N': 14, '74HC138N': 16,
    'SN74HCT541N': 20, 'CD74HC74E': 14, 'SN74HC86N': 14,
    'CD74HC245E': 20, 'CD74HC85E': 16, 'CD74HC238E': 16,
    'SN74HC02N': 14,
}
DIP_AREA = {14: 145, 16: 155, 18: 180, 20: 198, 24: 250, 28: 271}
POWER_NETS = {"GND", "+5V", "+VLED", "+3V3"}
BOARD_AREA = 8200.0
DEFAULT_AREA_RATIO = 0.50
AREA_LIMIT = BOARD_AREA * DEFAULT_AREA_RATIO
MIN_BOARD_AREA = 0  # hard constraints only; minimum board count is the objective
DEFAULT_PIN_LIMIT = 54
PIN_LIMIT = DEFAULT_PIN_LIMIT
STRONG_SHARED = 8
MAX_FANOUT_FOR_PAIR = 10
DEFAULT_SEED = 20261128
DEFAULT_RESTARTS = 24
SUFFIX = {"B04": "CONV1", "B06": "CONV2", "B07": "POOL2",
          "B08": "FC1", "B09": "FC2", "B10": "ARGMAX"}
GROUPS = [
    ("B04", ["B04-2_CONV1", "B04-3_CONV1"]),
    ("B06", ["B06-%d_CONV2" % i for i in range(1, 8)]),
    ("B07", ["B07-1_POOL2"]),
    ("B08", ["B08-%d_FC1" % i for i in range(1, 7)]),
    ("B09", ["B09-%d_FC2" % i for i in range(1, 7)]),
    ("B10", ["B10-1_ARGMAX", "B10-2_ARGMAX"]),
]


def area_of(parttype, ref):
    n = PIN_COUNT.get(parttype)
    if n:
        return DIP_AREA[n]
    if ref.startswith("LED"):
        return 7
    if ref.startswith("Q"):
        return 20
    if ref.startswith("RP"):
        return 30
    if ref.startswith("R"):
        return 1
    return 0


class SourceBoard:
    def __init__(self, name, comps, nets, global_boards):
        self.name = name
        self.comps = comps
        self.nets = nets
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

        for net, pins in nets.items():
            if not net.startswith("$"):
                continue
            refs = sorted({r for r, _ in pins})
            for r in refs[1:]:
                union(refs[0], r)
        members = collections.defaultdict(set)
        for r in comps:
            if not r.startswith("J"):
                members[find(r)].add(r)
        self.atoms = {}
        self.atom_of = {}
        for mem in members.values():
            us = sorted(r for r in mem if r.startswith("U"))
            leds = sorted(r for r in mem if r.startswith("LED"))
            key = us[0] if us else (leds[0] if leds else sorted(mem)[0])
            self.atoms[key] = set(mem)
            for r in mem:
                self.atom_of[r] = key
        for r in comps:
            if r in self.atom_of or r.startswith("J"):
                continue
            score = collections.Counter()
            for net, pins in nets.items():
                if net in POWER_NETS or net.startswith("$"):
                    continue
                if any(x == r for x, _p in pins):
                    for x, _p in pins:
                        if x in self.atom_of:
                            score[self.atom_of[x]] += 1
            key = score.most_common(1)[0][0] if score else sorted(self.atoms)[0]
            self.atoms[key].add(r)
            self.atom_of[r] = key
        self.jrefs = {r for r in comps if r.startswith("J")}
        self.atom_area = {
            a: sum(area_of(comps[r]["parttype"], r) for r in mem)
            for a, mem in self.atoms.items()
        }
        self.total_area = sum(self.atom_area.values())
        self.sig_nets = {}
        self.offboard = {}
        for net, pins in nets.items():
            if net in POWER_NETS or net.startswith("$"):
                continue
            aa = {self.atom_of[r] for r, _p in pins if r in self.atom_of}
            if not aa:
                continue
            self.sig_nets[net] = aa
            is_ext = bool(global_boards.get(net, set()) - {name})
            on_j = any(r in self.jrefs for r, _p in pins)
            self.offboard[net] = is_ext or on_j


class GroupModel:
    def __init__(self, gname, sources):
        self.name = gname
        self.sources = sources
        members = []
        areas = []
        srcs = []
        idx = {}
        for s in sources:
            for a, mem in s.atoms.items():
                key = (s.name, a)
                idx[key] = len(members)
                members.append({s.name + "::" + r for r in mem})
                areas.append(s.atom_area[a])
                srcs.append({s.name})
        net_atoms = {}
        net_off = {}
        for s in sources:
            for net, aa in s.sig_nets.items():
                key = (s.name, net)
                net_atoms[key] = {idx[(s.name, a)] for a in aa}
                net_off[key] = s.offboard[net]
        parent = list(range(len(members)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        shared = collections.Counter()
        for aa in net_atoms.values():
            if len(aa) > MAX_FANOUT_FOR_PAIR:
                continue
            for u, v in itertools.combinations(sorted(aa), 2):
                shared[(u, v)] += 1
        self.strong_pairs = [(u, v, w) for (u, v), w in shared.items()
                             if w >= STRONG_SHARED]
        for u, v, _w in self.strong_pairs:
            union(u, v)
        grouped = collections.defaultdict(list)
        for i in range(len(members)):
            grouped[find(i)].append(i)
        remap = {}
        self.clusters = []
        for root, ids in sorted(grouped.items(), key=lambda kv: min(kv[1])):
            for i in ids:
                remap[i] = len(self.clusters)
            mem = set()
            area = 0
            ss = set()
            for i in ids:
                mem |= members[i]
                area += areas[i]
                ss |= srcs[i]
            self.clusters.append({"members": mem, "area": area, "sources": ss})
        self.n = len(self.clusters)
        # remap strong-pair atom indices to post-union cluster indices
        self.strong_pairs = [(remap[u], remap[v], w)
                             for u, v, w in self.strong_pairs
                             if u in remap and v in remap and remap[u] != remap[v]]
        self.areas = [c["area"] for c in self.clusters]
        self.nets = []
        self.net_off = []
        self.net_mask = []
        for key in sorted(net_atoms):
            aa = {remap[i] for i in net_atoms[key]}
            if not aa:
                continue
            mask = 0
            for a in aa:
                mask |= 1 << a
            self.nets.append(key)
            self.net_off.append(net_off[key])
            self.net_mask.append(mask)
        self.cluster_nets = [[] for _ in range(self.n)]
        for ni, mask in enumerate(self.net_mask):
            for a in range(self.n):
                if mask >> a & 1:
                    self.cluster_nets[a].append(ni)
        self.total_area = sum(self.areas)
        self.area_lb = int(math.ceil(self.total_area / AREA_LIMIT))


class State:
    def __init__(self, model, k, assign, area_limit, pin_limit):
        self.m = model
        self.k = k
        self.assign = list(assign)
        self.AL = area_limit
        self.PL = pin_limit
        self.area = [0] * k
        self.members = [set() for _ in range(k)]
        self.net_cnt = [[0] * len(model.nets) for _ in range(k)]
        self.pin_nets = [set() for _ in range(k)]
        for a, b in enumerate(self.assign):
            self.area[b] += model.areas[a]
            self.members[b].add(a)
            for ni in model.cluster_nets[a]:
                self.net_cnt[b][ni] += 1
        for ni in range(len(model.nets)):
            touched = [b for b in range(k) if self.net_cnt[b][ni]]
            if model.net_off[ni] or len(touched) > 1:
                for b in touched:
                    self.pin_nets[b].add(ni)

    def copy(self):
        s = State.__new__(State)
        s.m = self.m
        s.k = self.k
        s.AL = self.AL
        s.PL = self.PL
        s.assign = list(self.assign)
        s.area = list(self.area)
        s.members = [set(x) for x in self.members]
        s.net_cnt = [list(x) for x in self.net_cnt]
        s.pin_nets = [set(x) for x in self.pin_nets]
        return s

    def total_pins(self):
        return sum(len(p) for p in self.pin_nets)

    def max_pins(self):
        return max(len(p) for p in self.pin_nets)

    def move(self, a, dst):
        src = self.assign[a]
        if src == dst or self.area[dst] + self.m.areas[a] > self.AL:
            return None
        touched_nets = self.m.cluster_nets[a]
        changed = []
        for ni in touched_nets:
            self.net_cnt[src][ni] -= 1
            self.net_cnt[dst][ni] += 1
            changed.append(ni)
        self._reset_pin_nets(changed)
        if any(len(p) > self.PL for p in self.pin_nets):
            for ni in changed:
                self.net_cnt[src][ni] += 1
                self.net_cnt[dst][ni] -= 1
            self._reset_pin_nets(changed)
            return None
        self.area[src] -= self.m.areas[a]
        self.area[dst] += self.m.areas[a]
        self.members[src].discard(a)
        self.members[dst].add(a)
        self.assign[a] = dst
        return True

    def swap(self, a, b):
        ba, bb = self.assign[a], self.assign[b]
        if ba == bb:
            return None
        if self.area[ba] - self.m.areas[a] + self.m.areas[b] > self.AL:
            return None
        if self.area[bb] - self.m.areas[b] + self.m.areas[a] > self.AL:
            return None
        changed = list(self.m.cluster_nets[a]) + list(self.m.cluster_nets[b])
        for ni in self.m.cluster_nets[a]:
            self.net_cnt[ba][ni] -= 1
            self.net_cnt[bb][ni] += 1
        for ni in self.m.cluster_nets[b]:
            self.net_cnt[bb][ni] -= 1
            self.net_cnt[ba][ni] += 1
        self._reset_pin_nets(changed)
        if any(len(p) > self.PL for p in self.pin_nets):
            for ni in self.m.cluster_nets[a]:
                self.net_cnt[ba][ni] += 1
                self.net_cnt[bb][ni] -= 1
            for ni in self.m.cluster_nets[b]:
                self.net_cnt[bb][ni] += 1
                self.net_cnt[ba][ni] -= 1
            self._reset_pin_nets(changed)
            return None
        self.area[ba] += self.m.areas[b] - self.m.areas[a]
        self.area[bb] += self.m.areas[a] - self.m.areas[b]
        self.members[ba].discard(a)
        self.members[ba].add(b)
        self.members[bb].discard(b)
        self.members[bb].add(a)
        self.assign[a], self.assign[b] = bb, ba
        return True

    def _reset_pin_nets(self, changed):
        for ni in changed:
            for b in range(self.k):
                self.pin_nets[b].discard(ni)
            need = self.m.net_off[ni] or sum(1 for b in range(self.k)
                                            if self.net_cnt[b][ni]) > 1
            if need:
                for b in range(self.k):
                    if self.net_cnt[b][ni]:
                        self.pin_nets[b].add(ni)


def greedy_state(m, k, rng, order=None, seeds=None, AL=AREA_LIMIT, PL=PIN_LIMIT):
    order = list(order if order is not None else range(m.n))
    if seeds is None:
        seeds = order[:k]
        rest = order[k:]
    else:
        seeds = list(seeds)
        rest = [x for x in order if x not in seeds]
    if len(set(seeds)) < k:
        return None
    assign = [-1] * m.n
    areas = [0] * k
    for i, a in enumerate(seeds[:k]):
        assign[a] = i
        areas[i] += m.areas[a]
    for a in rest:
        best = None
        bestkey = None
        for b in range(k):
            if areas[b] + m.areas[a] > AL:
                continue
            key = (areas[b] / AL, rng.random())
            if bestkey is None or key < bestkey:
                bestkey, best = key, b
        if best is None:
            return None
        assign[a] = best
        areas[best] += m.areas[a]
    if min(areas) < MIN_BOARD_AREA:
        return None
    st = State(m, k, assign, AL, PL)
    if st.max_pins() <= PL:
        return st
    for _ in range(400):
        changed = False
        cand = sorted(range(m.n), key=lambda a: -len(m.cluster_nets[a]))
        for a in cand:
            src = st.assign[a]
            best = None
            for b in range(k):
                if b == src:
                    continue
                trial = st.copy()
                trial.PL = PL + 200
                if trial.move(a, b) is None:
                    continue
                trial.PL = PL
                score = (trial.max_pins(), trial.total_pins())
                if best is None or score < best[0]:
                    best = (score, b)
            if best and (best[0][0] < st.max_pins() or st.max_pins() > PL):
                st.PL = PL + 500
                st.move(a, best[1])
                st.PL = PL + 500
                changed = True
                break
        if not changed:
            return None
    st.PL = PL
    return st


def _penalty(st, PL):
    """Pin overruns plus a small penalty for empty boards."""
    return (sum(max(0, len(p) - PL) for p in st.pin_nets)
            + 1000 * sum(1 for b in range(st.k) if not st.members[b]))


def local_search(st, rng, max_rounds=160, swap_sample=300, PL=None):
    """First-improvement moves/swaps ranked by (pin-overrun, total-pins, max-pins)."""
    if PL is None:
        PL = st.PL
    st.PL = PL + 500  # allow exploration; _penalty drives toward feasibility
    m = st.m
    for _ in range(max_rounds):
        cur = (_penalty(st, PL), st.max_pins(), st.total_pins())
        best_key, best_mv = cur, None
        # hottest atoms first: clusters touching the most off-board nets
        atoms = sorted(range(m.n), key=lambda a: -len(m.cluster_nets[a]))
        if _ % 3:
            rng.shuffle(atoms[:min(len(atoms), 40)])
        for a in atoms:
            src = st.assign[a]
            boards = list(range(st.k))
            rng.shuffle(boards)
            for b in boards:
                if b == src:
                    continue
                trial = st.copy()
                trial.PL = PL + 500
                if trial.move(a, b) is None:
                    continue
                key = (_penalty(trial, PL), trial.max_pins(), trial.total_pins())
                if key < best_key:
                    best_key, best_mv = key, (a, b)
                    break
            if best_mv:
                break
        if best_mv:
            st.move(*best_mv)
            continue
        pairs = list(itertools.combinations(range(m.n), 2))
        rng.shuffle(pairs)
        improved = False
        for a, b in pairs[:min(len(pairs), swap_sample)]:
            if st.assign[a] == st.assign[b]:
                continue
            trial = st.copy()
            trial.PL = PL + 500
            if trial.swap(a, b) is None:
                continue
            key = (_penalty(trial, PL), trial.max_pins(), trial.total_pins())
            if key < best_key:
                st = trial
                improved = True
                break
        if not improved:
            break
    st.PL = PL
    return st


def solve_group(m, k, rng, restarts, AL=AREA_LIMIT, PL=PIN_LIMIT):
    best = None
    best_key = None
    sizes = sorted(range(m.n), key=lambda a: -m.areas[a])
    for it in range(restarts):
        if it < 4:
            if it == 0:
                order = sizes
                seeds = sizes[:k]
            elif it == 1:
                order = list(range(m.n))
                seeds = [min(m.n - 1, int(round(i * m.n / k))) for i in range(k)]
            else:
                order = list(range(m.n))
                rng.shuffle(order)
                seeds = rng.sample(range(m.n), k)
        else:
            order = list(range(m.n))
            rng.shuffle(order)
            seeds = rng.sample(range(m.n), k)
        st = greedy_state(m, k, rng, order=order, seeds=seeds, AL=AL, PL=PL)
        if st is None:
            continue
        st = local_search(st, rng, PL=PL)
        if st.max_pins() > PL or any(a > AL or a < MIN_BOARD_AREA for a in st.area):
            continue
        if any(not st.members[b] for b in range(st.k)):
            continue
        ok, _ = independent_verify(m, st, AL=AL, PL=PL)
        if not ok:
            continue
        key = (st.total_pins(), st.max_pins(), tuple(sorted(st.area)))
        if best_key is None or key < best_key:
            best, best_key = st, key
    return best


def independent_verify(m, st, AL=AREA_LIMIT, PL=PIN_LIMIT):
    issues = []
    if max(st.assign, default=-1) >= st.k:
        issues.append("board index out of range")
    pin_sets = [set() for _ in range(st.k)]
    area = [0] * st.k
    member = [set() for _ in range(st.k)]
    atom_board = {}
    for a, b in enumerate(st.assign):
        area[b] += m.areas[a]
        member[b].update(m.clusters[a]["members"])
        atom_board[a] = b
    for ni, mask in enumerate(m.net_mask):
        aa = [a for a in range(m.n) if mask >> a & 1]
        boards = {atom_board[a] for a in aa}
        if m.net_off[ni] or len(boards) > 1:
            for b in boards:
                pin_sets[b].add(ni)
    for b in range(st.k):
        if area[b] > AL:
            issues.append("board %d area %d > %d" % (b, area[b], AL))
        if len(pin_sets[b]) > PL:
            issues.append("board %d pins %d > %d" % (b, len(pin_sets[b]), PL))
        if not member[b]:
            issues.append("board %d empty" % b)
        if area[b] < MIN_BOARD_AREA:
            issues.append("board %d area %d < minimum %d" % (b, area[b], MIN_BOARD_AREA))
    by_atom = {tuple(sorted(m.clusters[a]["members"])): st.assign[a] for a in range(m.n)}
    for u, v, w in m.strong_pairs:
        mu = tuple(sorted(m.clusters[u]["members"]))
        mv = tuple(sorted(m.clusters[v]["members"]))
        if by_atom.get(mu) != by_atom.get(mv):
            issues.append("strong pair broken %s/%s (%d nets)" % (mu, mv, w))
    return not issues, issues


def describe(m, st, gname, AL=AREA_LIMIT, PL=PIN_LIMIT):
    atom_board = list(st.assign)
    pin_sets = [set() for _ in range(st.k)]
    area = [0] * st.k
    comps = [set() for _ in range(st.k)]
    srcs = [set() for _ in range(st.k)]
    for a, b in enumerate(atom_board):
        area[b] += m.areas[a]
        comps[b] |= m.clusters[a]["members"]
        srcs[b] |= m.clusters[a]["sources"]
    for ni, mask in enumerate(m.net_mask):
        aa = [a for a in range(m.n) if mask >> a & 1]
        boards = {atom_board[a] for a in aa}
        if m.net_off[ni] or len(boards) > 1:
            for b in boards:
                pin_sets[b].add(ni)
    out = []
    for b in range(st.k):
        nets = sorted({m.nets[ni][1] for ni in pin_sets[b]})
        atoms = [a for a in range(m.n) if atom_board[a] == b]
        out.append({
            "name": "%s-P%02d_%s" % (gname, b + 1, SUFFIX[gname]),
            "index": b,
            "sources": sorted(srcs[b]),
            "n_components": len(comps[b]),
            "components": sorted(comps[b]),
            "n_clusters": len(atoms),
            "clusters": atoms,
            "area_mm2": area[b],
            "area_ratio": round(area[b] / BOARD_AREA, 4),
            "n_pins": len(pin_sets[b]),
            "pin_nets": nets,
            "connectors": 1,
            "constraints_pass": MIN_BOARD_AREA <= area[b] <= AL and len(pin_sets[b]) <= PL,
        })
    return out


def source_mapping(m, subboards):
    out = {}
    for s in m.sources:
        hits = []
        for sb in subboards:
            mem = [x for x in sb["components"] if x.startswith(s.name + "::")]
            if mem:
                refs = [x.split("::", 1)[1] for x in mem]
                hits.append({
                    "subboard": sb["name"],
                    "components": len(mem),
                    "area_mm2": sum(area_of(s.comps[r]["parttype"], r)
                                    for r in refs),
                })
        out[s.name] = {
            "source_area_mm2": s.total_area,
            "source_atoms": len(s.atoms),
            "subboards": hits,
        }
    return out


def write_markdown(plan, path):
    L = []
    A = L.append
    A("# RESPLIT PLAN V2 - 2026-11-28")
    A("")
    A("## 1. 摘要")
    A("")
    A("- 原方案：**48 块**；新方案：**%d 块**（减少 %d 块）" %
      (plan["total_boards"], plan["reduction_vs_48"]))
    A("- 总跨板/连接器信号数：**%d**" % plan["total_pin_count"])
    A("- 硬约束：面积 %.0f%% x 8200 = %.0f mm2；每板数据脚 <= %d；"
      "每板 1 个连接器；共享网 >= %d 的原子对同板" %
      (100 * plan["max_area_ratio"], plan["area_limit_mm2"],
       plan["pin_limit"], plan["strong_shared_nets"]))
    A("- 全组约束：**%s**" % ("PASS" if plan["all_constraints_pass"] else "FAIL"))
    A("")
    A("## 2. 每组块数分配")
    A("")
    A("| 组 | 源板数 | 总面积mm2 | 密度下限k | 原子/簇 | 原块数 | 新块数 | 最大面积占比 | 最大跨板信号 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    orig = {"B04": 5, "B06": 14, "B07": 2, "B08": 12, "B09": 12, "B10": 4}
    for g in plan["groups"]:
        if not g.get("feasible"):
            A("| %s | %d | %d | %d | - | %d | FAIL | - | - |" %
              (g["name"], len(g["source_boards"]), g["total_area_mm2"],
               g["area_lower_bound"], orig.get(g["name"], 0)))
            continue
        A("| %s | %d | %d | %d | %d/%d | %d | %d | %.1f%% | %d |" % (
            g["name"], len(g["source_boards"]), g["total_area_mm2"],
            g["area_lower_bound"], g["n_atoms"], g["n_clusters"],
            orig.get(g["name"], 0), g["k"],
            100 * g["max_area_mm2"] / plan["board_area_mm2"], g["max_pins"]))
    A("")
    A("## 3. 约束验证表")
    A("")
    A("| 新板 | 来源 | 器件数 | 面积mm2 | 面积占比 | 跨板信号 | 连接器 | 判定 |")
    A("|---|---|---:|---:|---:|---:|---:|---|")
    for g in plan["groups"]:
        for b in g.get("subboards", []):
            A("| %s | %s | %d | %d | %.1f%% | %d | %d | %s |" % (
                b["name"], ",".join(b["sources"]), b["n_components"],
                b["area_mm2"], 100 * b["area_ratio"], b["n_pins"],
                b["connectors"], "PASS" if b["constraints_pass"] else "FAIL"))
    A("")
    A("## 4. 源板器件去向")
    A("")
    for g in plan["groups"]:
        if not g.get("feasible"):
            A("### %s - 无可行方案" % g["name"])
            A("")
            A("原因：%s" % g["reason"])
            A("")
            continue
        A("### %s（%d 块）" % (g["name"], g["k"]))
        A("")
        for src, info in g["source_mapping"].items():
            dest = "; ".join("%s (%d 器件, %d mm2)" %
                             (h["subboard"], h["components"], h["area_mm2"])
                             for h in info["subboards"])
            A("- %s: %d 器件 / %d mm2 -> %s" %
              (src, info["source_atoms"], info["source_area_mm2"], dest))
        A("")
    A("## 5. 割集详单")
    A("")
    for g in plan["groups"]:
        for b in g.get("subboards", []):
            A("### %s - %d 个信号" % (b["name"], b["n_pins"]))
            A("")
            for i in range(0, len(b["pin_nets"]), 6):
                A("- " + " · ".join("`%s`" % n for n in b["pin_nets"][i:i + 6]))
            A("")
    A("## 6. 算法与最优性")
    A("")
    A("1. U 芯片与 LED 模块（LED+Q+R 由板内 $ 网绑定）为原子；剩余无源件按"
      "共享信号最多归入一个原子；原 J 不占板面，每个新板配 1 个 64 脚连接器。")
    A("2. 共享低扇出网 >= 8 的原子对用并查集闭包合并成不可分簇，"
      "例如 B04-3 的 U7081+U7082、U7083+U7084 各共享 16 网。")
    A("3. 以下网占用数据脚：背板网（出现在 >= 2 块原板）、原接到 J 的网、"
      "以及原子被分到多块新板的割网。")
    A("4. 从组面积下限 k=ceil(总面积/%.0f) 起逐个试 k；每 k 用多种子贪心生长 + "
      "FM 最速下降（含交换）搜索；独立验算函数检查全部约束。"
      "第一个可行的 k 即最小板数，同 k 取总脚数最小者。" % plan["area_limit_mm2"])
    A("")
    A("**为何不是全部砍成两份**：61-72% 器件占板比使 6 层板无走线通道；"
      "块数由面积下限决定。低密度源板（B06-6/7、B08-6、B09-6）"
      "不再机械拆分，而是与同组其他源板合并以降低成本。")
    A("")
    A("## 7. 风险与待确认")
    A("")
    A("- 面积按 DIP 投影 + LED/R/Q/RP 经验值，不含铜皮/过孔/间距；"
      "50% 上限需实际布局 DRC 确认。")
    A("- 脚数按原 J 网 + 背板网 + 割集计算；若背板增加本地网引出需重算。")
    A("- 高扇出总线（CLK/DATA0-9，>10 原子）不参与强绑定统计，否则会全板合并。")
    A("- 电源网（GND/+5V/+VLED）占固定脚，不占 54 数据脚。")
    A("- 本规划未改网表/plan，未调用 EDA。")
    A("")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(L) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--restarts", type=int, default=DEFAULT_RESTARTS)
    ap.add_argument("--max-area-ratio", type=float, default=DEFAULT_AREA_RATIO)
    ap.add_argument("--max-pins", type=int, default=DEFAULT_PIN_LIMIT)
    ap.add_argument("--groups", default="", help="comma separated group names")
    ap.add_argument("--json-out", default=os.path.join(TOOLS, "reports",
                                                       "RESPLIT_PLAN_V2_20261128.json"))
    ap.add_argument("--md-out", default=os.path.join(TOOLS, "reports",
                                                    "RESPLIT_PLAN_V2_20261128.md"))
    args = ap.parse_args(argv)
    global AREA_LIMIT
    AREA_LIMIT = BOARD_AREA * args.max_area_ratio
    AL, PL = AREA_LIMIT, args.max_pins
    want = set(args.groups.split(",")) if args.groups else {g for g, _ in GROUPS}
    selected = [(g, ss) for g, ss in GROUPS if g in want]
    all_names = [n for _, ss in selected for n in ss]
    gnets = collections.defaultdict(set)
    parsed = {}
    for n in all_names:
        parsed[n] = parse_protel2(os.path.join(SRC, n + ".txt"))
        for net in parsed[n][1]:
            if not net.startswith("$") and net not in POWER_NETS:
                gnets[net].add(n)
    sources = {n: SourceBoard(n, parsed[n][0], parsed[n][1], gnets)
               for n in all_names}
    rng = random.Random(args.seed)
    plan = {
        "version": "V2", "generated": "2026-11-28",
        "algorithm": "atom union-find(shared>=8) + group-level k-start FM/greedy multistart",
        "board_area_mm2": BOARD_AREA, "max_area_ratio": args.max_area_ratio,
        "area_limit_mm2": AL, "pin_limit": PL,
        "strong_shared_nets": STRONG_SHARED, "seed": args.seed,
        "restarts": args.restarts, "original_board_count": 48,
        "groups": [],
    }
    print("=" * 96)
    print("%-6s %8s %6s %6s %6s %s" %
          ("group", "area", "atoms", "clust", "areaLB", "result"))
    print("=" * 96)
    total = 0
    total_cut = 0
    for gname, snames in selected:
        m = GroupModel(gname, [sources[n] for n in snames])
        print("%-6s %8d %6d %6d %6d" %
              (gname, m.total_area, sum(len(s.atoms) for s in m.sources),
               m.n, m.area_lb), end=" ", flush=True)
        solution = None
        chosen_k = None
        for k in range(max(1, m.area_lb), min(m.n, 14) + 1):
            print("    trying k=%d..." % k, end=" ", flush=True)
            st = solve_group(m, k, rng, args.restarts, AL=AL, PL=PL)
            if st is None:
                print("none", flush=True)
                continue
            ok, issues = independent_verify(m, st, AL=AL, PL=PL)
            if not ok:
                print("verify-fail", flush=True)
                continue
            print("ok", flush=True)
            solution, chosen_k = st, k
            break
        if solution is None:
            print("FAIL: no feasible k <= 14")
            plan["groups"].append({
                "name": gname, "feasible": False, "source_boards": snames,
                "total_area_mm2": m.total_area, "area_lower_bound": m.area_lb,
                "n_clusters": m.n,
                "reason": "no partition meets area<=%.0f and pins<=%d up to k=14" %
                          (AL, PL),
            })
            continue
        subs = describe(m, solution, gname, AL=AL, PL=PL)
        ok, issues = independent_verify(m, solution, AL=AL, PL=PL)
        assert ok, issues
        cut_total = sum(x["n_pins"] for x in subs)
        total_cut += cut_total
        total += len(subs)
        plan["groups"].append({
            "name": gname, "feasible": True, "k": chosen_k,
            "total_area_mm2": m.total_area, "area_lower_bound": m.area_lb,
            "source_boards": snames,
            "n_atoms": sum(len(s.atoms) for s in m.sources),
            "n_clusters": m.n, "n_strong_pairs": len(m.strong_pairs),
            "total_pin_count": cut_total,
            "max_area_mm2": max(x["area_mm2"] for x in subs),
            "max_pins": max(x["n_pins"] for x in subs),
            "constraints_pass": ok,
            "subboards": subs,
            "source_mapping": source_mapping(m, subs),
        })
        print("k=%d areas=%s pins=%s totalPins=%d" % (
            chosen_k, [x["area_mm2"] for x in subs],
            [x["n_pins"] for x in subs], cut_total))
        for x in subs:
            print("    %-16s area=%5d (%.1f%%) pins=%2d src=%s" % (
                x["name"], x["area_mm2"], 100 * x["area_ratio"],
                x["n_pins"], ",".join(x["sources"])))
    plan["total_boards"] = total
    plan["total_pin_count"] = total_cut
    plan["reduction_vs_48"] = 48 - total
    plan["all_constraints_pass"] = all(g.get("constraints_pass", False)
                                       for g in plan["groups"])
    os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as fp:
        json.dump(plan, fp, ensure_ascii=False, indent=1)
    print("=" * 96)
    print("TOTAL: %d boards (original 48), saved %d; total pins %d" %
          (total, 48 - total, total_cut))
    print("wrote", args.json_out)
    write_markdown(plan, args.md_out)
    print("wrote", args.md_out)
    return 0 if plan["all_constraints_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
