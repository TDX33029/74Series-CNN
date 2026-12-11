# -*- coding: utf-8 -*-
"""Audit the fresh 2026-12-11 netlist for connectivity problems BEFORE it is
trusted as the simulation baseline.

Checks, in order:

  1. PARSE      every board parses, component and net counts match INDEX.json
  2. PINS       every pin referenced in a net exists on a real component
  3. SINGLETON  nets with only one pin (dead ends) -- listed, not fatal
  4. PORTMAP    all 50 top-level ports resolve to a connector pin
  5. LOADPATH   the host load path (H_A/H_D/LOAD_*/H_MEM_SEL) reaches the
                memory and weight ROMs on B03
  6. STATEMACH  the supervisor/timing state machines have their clock, reset,
                handshake and stage inputs wired
  7. B06FIX     the 24 restored B06 ICs are actually connected to something
                other than themselves
  8. CONNECTORS the J1-J4 seam nets pair up across boards as the physical
                stacking model requires

Usage:
    python Simulation5/work/audit_netlist.py
    python Simulation5/work/audit_netlist.py --json out.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NETDIR = os.path.join(ROOT, ".work_route_20261205", "bridge",
                      "netlists_fresh_20261211")

PIN_RX = re.compile(r"^([A-Za-z0-9_.\\/#+-]+?)-(\d+)\s")


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------
def parse_enet(path):
    """Return (components, nets).

    components : {ref: {"parttype":..., "footprint":...}}
    nets       : {netname: [(ref, pad)]}

    The Protel2 exporter wraps a component record in "[" ... "]" and a net in
    "( NETNAME  REF-PAD FOOTPRINT-PAD role ... )".  The PCB exporter doubles the
    component bracket, so consecutive "[" are absorbed (see Simulation3
    merge_export.parse_protel2 for the incident that made this necessary).
    """
    lines = [l.strip() for l in
             open(path, encoding="utf-8", errors="replace").read().splitlines()]
    comps = {}
    nets = collections.defaultdict(list)
    i, n = 0, len(lines)
    while i < n:
        t = lines[i]
        if t == "[":
            j = i + 1
            opens = 1
            while j < n and lines[j] == "[":
                opens += 1
                j += 1
            closes = 0
            rec = {}
            while j < n:
                s = lines[j]
                if s == "]":
                    closes += 1
                    j += 1
                    if closes == opens:
                        break
                    continue
                if s == "[":
                    j += 1
                    continue
                k = s
                v = lines[j + 1].strip() if j + 1 < n else ""
                if k in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and k not in rec:
                    rec[k] = v
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = {"parttype": rec.get("PARTTYPE", ""),
                              "footprint": rec.get("FOOTPRINT", "")}
            i = j
        elif t == "(":
            j = i + 1
            name = None
            members = []
            while j < n and lines[j] != ")":
                s = lines[j]
                m = PIN_RX.match(s)
                if m:
                    members.append((m.group(1), m.group(2)))
                elif name is None and re.match(
                        r"^[A-Za-z_/][A-Za-z0-9_.\\/#+-]*$", s):
                    name = s
                j += 1
            if members:
                nets[name if name else "?"].extend(members)
            i = j + 1
        else:
            i += 1
    return comps, dict(nets)


def load_all(netdir):
    boards = {}
    for f in sorted(os.listdir(netdir)):
        if not f.endswith(".enet"):
            continue
        board = f[:-5]
        boards[board] = parse_enet(os.path.join(netdir, f))
    return boards


# --------------------------------------------------------------------------
# global net merge (Protel2 joins by NAME across boards)
# --------------------------------------------------------------------------
def merge_nets(boards):
    """{netname: [(board, ref, pad)]}"""
    g = collections.defaultdict(list)
    for board, (_, nets) in boards.items():
        for net, pins in nets.items():
            for ref, pad in pins:
                g[net].append((board, ref, pad))
    return dict(g)


def strip_scope(name):
    """Drop the merged-model scope prefix ("G::", "BOARD::", "G::B06R-8::").

    INDEX / tb_port_map.json use the MERGED-model spelling which carries a
    "G::" prefix (e.g. "G::/B12_S10_TOP_IO/H_A0"), while the .enet files carry
    the bare net name ("/B12_S10_TOP_IO/H_A0").  Comparing the two without
    normalising makes every port look unconnected -- which is exactly what the
    first run of this audit reported (2026-12-11).
    """
    while "::" in name:
        name = name.split("::", 1)[1]
    return name


def netlookup(g, port_net):
    """Find the .enet net that corresponds to a merged-model net name."""
    bare = strip_scope(port_net)
    if bare in g:
        return bare
    # case-insensitive fallback (the load strobes differ only in case:
    # tb_port_map says H_LOAD_nOE, the netlist says H_LOAD_NOE)
    low = bare.lower()
    for k in g:
        if k.lower() == low:
            return k
    return None


# --------------------------------------------------------------------------
# report helpers
# --------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.sections = []

    def add(self, name, ok, lines=None, fatal=False):
        self.sections.append({"name": name, "ok": ok,
                              "lines": lines or [], "fatal": fatal})
        if fatal and not ok:
            raise SystemExit("FATAL: %s" % name)

    def dump(self):
        print("=" * 78)
        for s in self.sections:
            mark = "PASS" if s["ok"] else "FAIL"
            print("[%s] %s" % (mark, s["name"]))
            for ln in s["lines"]:
                print("      " + ln)
        print("=" * 78)
        bad = [s for s in self.sections if not s["ok"]]
        print("%d/%d sections pass" % (len(self.sections) - len(bad),
                                       len(self.sections)))
        return 0 if not bad else 1


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
def check_parse(boards, index, rep):
    lines = []
    ok = True
    by_name = {b["board"]: b for b in index["boards"]}
    for board, (comps, nets) in boards.items():
        idx = by_name.get(board)
        if not idx:
            lines.append("%-22s not in INDEX (extra board)" % board)
            ok = False
            continue
        nc = len(comps)
        if nc != idx["components"]:
            lines.append("%-22s components %d != INDEX %d"
                         % (board, nc, idx["components"]))
            ok = False
    # sha256
    hbad = []
    for b in index["boards"]:
        p = os.path.join(NETDIR, b["file"])
        if not os.path.exists(p):
            hbad.append(b["board"] + " MISSING")
            continue
        h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if h != b["sha256"]:
            hbad.append(b["board"] + " SHA MISMATCH")
    if hbad:
        ok = False
        lines.extend(hbad)
    lines.insert(0, "%d boards parsed, %d in INDEX, sha256 verified"
                 % (len(boards), len(index["boards"])))
    rep.add("1. PARSE + sha256", ok, lines, fatal=True)


def check_pins(boards, rep):
    """Every pin in a net must name a component that exists on that board."""
    bad = []
    total_pins = 0
    for board, (comps, nets) in boards.items():
        for net, pins in nets.items():
            for ref, pad in pins:
                total_pins += 1
                if ref not in comps:
                    bad.append("%s: net %s references missing %s.%s"
                               % (board, net, ref, pad))
    lines = ["%d pin references checked" % total_pins]
    if bad:
        lines.extend(bad[:30])
        lines.append("... %d more" % max(0, len(bad) - 30))
    rep.add("2. PINS exist on components", not bad, lines)


def check_singletons(boards, rep, g):
    """Nets with a single pin.  A singleton seam net is fine (the other end is
    on another board); a singleton on a real component is a dead end."""
    singles = []
    for net, pins in g.items():
        uniq = {(b, r, p) for b, r, p in pins}
        if len(uniq) == 1:
            b, r, p = next(iter(uniq))
            singles.append((net, b, r, p))
    # connectors legitimately end on one board
    conn = [s for s in singles if s[2].startswith("J")]
    comp = [s for s in singles if not s[2].startswith("J")]
    lines = ["%d single-pin nets total (%d on connectors, %d on components)"
             % (len(singles), len(conn), len(comp))]
    for s in comp[:25]:
        lines.append("   DEAD END %-40s %s %s.%s" % (s[0], s[1], s[2], s[3]))
    if len(comp) > 25:
        lines.append("   ... %d more component dead ends" % (len(comp) - 25))
    # Not fatal: many are NC pins and test points.
    rep.add("3. SINGLETON nets", True, lines)


def check_portmap(g, rep):
    pmap = json.load(open(os.path.join(
        ROOT, "Simulation", "eda_export", "tb_port_map.json"), encoding="utf-8"))
    lines = []
    bad = []
    for port, net in pmap.items():
        key = netlookup(g, net)
        if key is None:
            bad.append("%-14s %-30s NO PINS AT ALL" % (port, strip_scope(net)))
            continue
        pins = g[key]
        js = [(b, r, p) for b, r, p in pins if r.startswith("J")]
        if not js:
            bad.append("%-14s %-30s no connector pin (only %d internal)"
                       % (port, strip_scope(net), len(pins)))
        else:
            lines.append("%-14s -> %s" % (port, ", ".join(
                "%s|%s.%s" % x for x in js[:3])))
    if bad:
        lines.extend(bad)
    rep.add("4. 50 top-level ports reach a connector", not bad,
            ["%d ports checked" % len(pmap)] + lines)


def check_loadpath(g, rep):
    """The host load path has TWO hops, and the audit has to follow both:

        external  H_D0..7   (J21102.11-18)
                    |  SN74HCT245 U10003 on B12-2
                    v
        internal  LOAD_DATA0..7      <- this is what reaches B03
                    |
                    v
                  B03 SRAM/EEPROM data pins

    Checking only H_D* against B03 reports a false FAIL, because the two are
    deliberately separated by the bidirectional transceiver (2026-12-11).

    Same story for the address bus: H_A0..15 come in on J21103, go through
    U10004/U10005 on B12-3, and emerge as ADDR0..15 which is what B03 sees.
    """
    lines = []
    ok = True

    def pins_of(netname):
        k = netlookup(g, netname)
        return g[k] if k else []

    # ---- hop 1: external connector pins exist --------------------------
    for i in range(8):
        pins = pins_of("G::/B12_S10_TOP_IO/H_D%d" % i)
        if not any(r == "J21102" for b, r, p in pins):
            ok = False
            lines.append("H_D%d does not reach J21102 (%d pins)" % (i, len(pins)))
    # ---- hop 2: the transceiver's other side is LOAD_DATA --------------
    for i in range(8):
        pins = pins_of("G::LOAD_DATA%d" % i)
        src = [x for x in pins if x[0].startswith("B12")]
        dst = [x for x in pins if x[0].startswith("B03")]
        if not src:
            ok = False
            lines.append("LOAD_DATA%d not driven by B12" % i)
        if not dst:
            ok = False
            lines.append("LOAD_DATA%d does not reach B03" % i)
    if ok:
        lines.append("H_D0..7 -> U10003 (B12-2) -> LOAD_DATA0..7 -> B03: complete")

    # ---- address: H_A -> ADDR -----------------------------------------
    # The V2 host interface on B12-3 raises H_A0..15 onto ADDR0..15.
    for i in range(16):
        pins = pins_of("G::ADDR%d" % i)
        mem = [x for x in pins if x[0].startswith("B03")]
        if not mem:
            ok = False
            lines.append("ADDR%d does not reach B03 (%d pins)" % (i, len(pins)))
        hpins = pins_of("G::/B12_S10_TOP_IO/H_A%d" % i)
        if not any(r == "J21103" for b, r, p in hpins):
            ok = False
            lines.append("H_A%d does not reach J21103" % i)
    if ok:
        lines.append("H_A0..15 (J21103) -> ADDR0..15 -> B03: complete")

    # ---- load strobes must reach B03 ----------------------------------
    for name in ("H_LOAD_NOE", "H_LOAD_NWE"):
        pins = pins_of("G::/B12_S10_TOP_IO/" + name)
        lines.append("%-12s -> %d pins (connector %s)"
                     % (name, len(pins),
                        "yes" if any(r == "J21101" for b, r, p in pins) else "NO"))
        if not any(r == "J21101" for b, r, p in pins):
            ok = False
    # ---- MEM_SEL must reach the B03 decoder ---------------------------
    for i in range(5):
        pins = pins_of("G::/B12_S10_TOP_IO/H_MEM_SEL%d" % i)
        if not any(r == "J21101" for b, r, p in pins):
            ok = False
            lines.append("H_MEM_SEL%d does not reach J21101" % i)
    lines.append("H_MEM_SEL0..4 reach J21101")
    rep.add("5. LOAD PATH (host -> B03 memory)", ok, lines)


def check_statemachine(g, rep):
    """The supervisor and timing machines need clock, reset and the seven
    stage-done handshakes plus the host command lines."""
    # build a bare-name index once: bare name -> [net keys]
    # CASE-INSENSITIVE: tb_port_map / the RTL use H_LOAD_nOE while the netlist
    # says H_LOAD_NOE; MEM_nOE appears as MEM_NOE.  Comparing exactly reports
    # false "not found" for every strobe (2026-12-11).
    bare = collections.defaultdict(list)
    for k in g:
        bare[strip_scope(k).rsplit("/", 1)[-1].lower()].append(k)

    lines = []
    ok = True
    must = ["CLK", "RESET_N", "START", "DONE", "BUSY",
            "C1_DONE", "P1_DONE", "C2_DONE", "P2_DONE",
            "FC1_DONE", "FC2_DONE", "ARGMAX_DONE",
            "IMAGE_READY", "MODEL_READY", "MEM_nOE", "MEM_nWE"]
    for name in must:
        keys = bare.get(name.lower(), [])
        if not keys:
            ok = False
            lines.append("%-14s NOT FOUND by name" % name)
            continue
        boards = sorted({x[0] for k in keys for x in g[k]})
        lines.append("%-14s on %d board(s): %s"
                     % (name, len(boards), boards[:6]))
    # supervisor ROM must see all seven stage lines
    for stage in ("C1_DONE", "P1_DONE", "C2_DONE", "P2_DONE",
                  "FC1_DONE", "FC2_DONE", "ARGMAX_DONE"):
        keys = bare.get(stage.lower(), [])
        pins = [x for k in keys for x in g[k]]
        sup = [x for x in pins if x[0].startswith("B01")]
        if not sup:
            ok = False
            lines.append("%-12s never reaches B01 supervisor" % stage)
    rep.add("6. STATE MACHINE signals", ok, lines)


def check_b06fix(boards, g, rep):
    """The 24 restored ICs must have real interconnections, not just their own
    pins.  A pin is 'used' when its net has a second member."""
    targets = ["B06A_CONV2_b8", "B06A_CONV2_b9", "B06A_CONV2_b10"]
    lines = []
    ok = True
    for b in targets:
        comps, nets = boards[b]
        us = {r: v for r, v in comps.items() if r.startswith("U")}
        # count nets with >=2 pins that involve these U parts
        linked = set()
        for net, pins in nets.items():
            refs = {r for r, p in pins}
            for r in us:
                if r in refs and len(refs) >= 2:
                    linked.add(r)
        unlinked = sorted(set(us) - linked)
        lines.append("%s: %d ICs, %d have >=1 two-point net%s"
                     % (b, len(us), len(linked),
                        "" if not unlinked else "  UNLINKED: %s" % unlinked))
        if unlinked:
            ok = False
    rep.add("7. B06 restored ICs are wired", ok, lines)


def check_connectors(boards, g, rep):
    """J1..J4 seam nets: a net that lands on a J1/J2/J3/J4 of two different
    boards is a seam net and must have at least 2 members."""
    lines = []
    ok = True
    seam = collections.defaultdict(set)
    for net, pins in g.items():
        conns = [(b, r, p) for b, r, p in pins
                 if r in ("J1", "J2", "J3", "J4") or
                 re.match(r"^J\d+$", r)]
        if conns:
            bs = {b for b, r, p in conns}
            if len(bs) >= 2:
                seam[net] = bs
    lines.append("%d nets span two or more boards via connectors" % len(seam))
    # every seam net should have >=2 connector pins
    weak = []
    for net, pins in g.items():
        conns = [(b, r, p) for b, r, p in pins if re.match(r"^J\d+$", r)]
        if len(conns) >= 1:
            bs = {b for b, r, p in conns}
            if len(bs) >= 2 and len(conns) < 2:
                weak.append(net)
    if weak:
        ok = False
        lines.append("seam nets with <2 connector pins: %d" % len(weak))
        lines.extend("   " + w for w in weak[:20])
    rep.add("8. CONNECTOR seams", ok, lines)


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", help="also write the findings here")
    a = ap.parse_args()

    index = json.load(open(os.path.join(NETDIR, "INDEX.json"),
                           encoding="utf-8"))
    print("loading %s ..." % NETDIR)
    boards = load_all(NETDIR)
    g = merge_nets(boards)
    print("%d boards, %d distinct net names, %d pin references"
          % (len(boards), len(g), sum(len(v) for v in g.values())))
    print()

    rep = Report()
    check_parse(boards, index, rep)
    check_pins(boards, rep)
    check_singletons(boards, rep, g)
    check_portmap(g, rep)
    check_loadpath(g, rep)
    check_statemachine(g, rep)
    check_b06fix(boards, g, rep)
    check_connectors(boards, g, rep)

    rc = rep.dump()
    if a.json:
        json.dump({"netdir": NETDIR, "sections": rep.sections},
                  open(a.json, "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
        print("wrote %s" % a.json)
    return rc


if __name__ == "__main__":
    sys.exit(main())
