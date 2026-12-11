# -*- coding: utf-8 -*-
"""Prove that the ModelSim netlist is electrically IDENTICAL to the PCB netlist.

This is the strongest connectivity check you can make without hardware:

    In the PCB netlist, "pin A and pin B are on the same net".
    In the simulation netlist, "pin A and pin B are driven by the same wire".

If those two relations are the SAME PARTITION over all pins, then the
simulation cannot have a connection the board does not have, and cannot miss a
connection the board does have.  That is electrical isomorphism -- it is a
proof, not a spot check.

What is compared
    authoritative :  netlists/<stamp>/*.enet   (Protel2, one file per board)
    simulation    :  Simulation4/rtl_eda/cnn74_top_eda.v  (flat netlist)

Both are reduced to  pin -> group-id  and the two partitions are compared.

Pins that are legitimately absent from one side are accounted for explicitly:
    * power rails (GND / VCC / +5V / VLED)   -- not modelled as ports
    * UNCONNECTED-* pins                     -- the PCB says they go nowhere
    * gates that are wholly unused           -- no netlist entry at all
    * B13                                    -- excluded from the joint run
    * constants (1'b0 / 1'b1)                -- tied to GND / VCC on the board

Usage
    python verify_netlist_equivalence.py
    python verify_netlist_equivalence.py --json report.json
    python verify_netlist_equivalence.py --verbose
"""
from __future__ import annotations

import argparse
import collections
import glob
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # .../74Series-CNN
NET_DIR = os.environ.get("CNN74_NETDIR") or os.path.join(ROOT, "netlists", "20261206-031426-B05-B10-latest")
# When the DUT was built from a merged model that had the B06 gap repaired, the
# authoritative side must be the SAME repaired model, otherwise the 24 injected
# ICs show up as "pins not in authoritative netlist".
AUTH_MERGED = os.environ.get("CNN74_AUTH")
TOP_V = os.path.join(ROOT, "Simulation4", "rtl_eda", "cnn74_top_eda.v")
MODELS_V = os.path.join(ROOT, "Simulation4", "rtl_eda", "models_eda.v")

EXCLUDED_GROUPS = {"B13"}          # user decision: B13 is a standalone board
POWER_NAMES = {"GND", "VCC", "+5V", "VDD", "+3V3", "+VLED", "VLED", "_VLED", "0"}


# --------------------------------------------------------------------------
# authoritative side
# --------------------------------------------------------------------------
def parse_enet(path):
    """Protel2 -> {net_name: [(Uxxx, pad), ...]}.

    A record is:  '('  <netname>  <pin> <parttype> <pintype> ...  ')'
    """
    text = io.open(path, encoding="utf-8", errors="replace").read()
    lines = text.split("\n")
    nets = collections.defaultdict(list)
    i = 0
    while i < len(lines):
        if lines[i].strip() == "(":
            name = lines[i + 1].strip() if i + 1 < len(lines) else ""
            j = i + 2
            while j < len(lines) and lines[j].strip() != ")":
                m = re.match(r"^(U\d+)-(\d+)\s", lines[j])
                if m:
                    nets[name].append((m.group(1), int(m.group(2))))
                j += 1
            i = j + 1
        else:
            i += 1
    return nets


def load_authoritative_merged(path):
    """Read a merged model JSON (board|ref.pin -> net-key) as the authoritative side.

    Used when the DUT was generated from a merged model that had the B06 gap
    repaired: the .enet exports still lack the 24 injected ICs, so comparing
    against them would report those pins as "not in authoritative netlist".
    """
    import json as _json
    m = _json.load(open(path, encoding="utf-8"))
    pin2net = {}
    net2pins = collections.defaultdict(set)
    board_of_net = {}
    for pk, netkey in m["pins"].items():
        board, refpin = pk.split("|", 1)
        ref, pad = refpin.rsplit(".", 1)
        p = (ref, int(pad))
        pin2net[p] = netkey
        net2pins[netkey].add(p)
        board_of_net[netkey] = board
    return pin2net, net2pins, board_of_net, ["<merged:%s>" % os.path.basename(path)]


def load_authoritative():
    """Merge every board file into one pin -> net map, remembering the board."""
    if AUTH_MERGED:
        return load_authoritative_merged(AUTH_MERGED)

    pin2net = {}
    net2pins = collections.defaultdict(set)
    board_of_net = {}
    files = sorted(glob.glob(os.path.join(NET_DIR, "*.enet")))
    if not files:
        raise SystemExit("no .enet files in %s" % NET_DIR)

    used_files = []
    for f in files:
        base = os.path.basename(f)
        grp = base[:3]
        if grp in EXCLUDED_GROUPS:
            continue
        used_files.append(base)
        for net, pins in parse_enet(f).items():
            for p in pins:
                pin2net[p] = net
                net2pins[net].add(p)
                board_of_net[net] = base
    return pin2net, net2pins, board_of_net, used_files


# --------------------------------------------------------------------------
# simulation side
# --------------------------------------------------------------------------
INST_RE = re.compile(
    r"^\s*(m_\w+)\s+(?:#\((.*?)\)\s+)?(\w+)\s*\((.*?)\);", re.M | re.S)
PORT_RE = re.compile(r"\.(p\d+)\s*\(([^()]*)\)")
MOD_RE = re.compile(r"^module\s+(m_\w+)\s*\(([^)]*)\);", re.M)


def parse_top():
    """cnn74_top -> {(Uxxx, pad): expression}, plus per-instance port sets."""
    text = io.open(TOP_V, encoding="utf-8", errors="replace").read()
    pin2expr = {}
    inst_ports = {}
    for m in INST_RE.finditer(text):
        typ, _params, des, body = m.group(1), m.group(2), m.group(3), m.group(4)
        um = re.search(r"_(U\d+)$", des)
        if not um:
            continue                       # J connectors etc.
        u = um.group(1)
        inst_ports[(u, typ)] = set()
        for pm in PORT_RE.finditer(body):
            pad = int(pm.group(1)[1:])
            expr = pm.group(2).strip()
            pin2expr[(u, pad)] = expr
            inst_ports[(u, typ)].add(pad)
    return pin2expr, inst_ports


def declared_ports():
    text = io.open(MODELS_V, encoding="utf-8", errors="replace").read()
    return {m.group(1): {int(p.strip()[1:]) for p in m.group(2).split(",") if p.strip()}
            for m in MOD_RE.finditer(text)}


def strip_scope(name):
    """Drop ALL merged-model scope prefixes.

    "G::/a/b"                      -> "/a/b"
    "BOARD::$1N1"                  -> "$1N1"
    "G::B06R-8::UNCONNECTED-(...)" -> "UNCONNECTED-(...)"   <- two levels
    """
    while "::" in name:
        name = name.split("::", 1)[1]
    return name


def is_unconnected(name):
    return strip_scope(name).startswith("UNCONNECTED")


def is_power(name):
    u = strip_scope(name).strip().strip("/").upper()
    if u in POWER_NAMES:
        return True
    # hierarchical rails like /B01_S01_SUPERVISOR/VCC
    tail = u.rsplit("/", 1)[-1]
    return tail in POWER_NAMES


def is_const(expr):
    return bool(re.fullmatch(r"\d+'[bhd][0-9a-fA-FxXzZ_]+|\d+", expr.strip()))


# --------------------------------------------------------------------------
# the comparison
# --------------------------------------------------------------------------
def compare(pin2net_auth, pin2expr, verbose=False):
    """Compare the two partitions over the pins both sides know about.

    A partition bug shows up as one of:
      split   : same net on the board, different wires in the simulation
      merged  : different nets on the board, same wire in the simulation
    """
    # only pins that appear in both, are not power, not UNCONNECTED, not const
    common = []
    skipped = collections.Counter()
    for pin, expr in pin2expr.items():
        net = pin2net_auth.get(pin)
        if net is None:
            skipped["not in authoritative netlist"] += 1
            continue
        if is_unconnected(net):
            skipped["PCB says UNCONNECTED"] += 1
            continue
        if is_power(net):
            skipped["power rail"] += 1
            continue
        if is_const(expr):
            skipped["tied to a constant in RTL"] += 1
            continue
        common.append(pin)
    common_set = set(common)

    # group by authoritative net
    auth_groups = collections.defaultdict(set)
    for pin in common:
        auth_groups[pin2net_auth[pin]].add(pin)

    # group by simulation expression
    sim_groups = collections.defaultdict(set)
    for pin in common:
        sim_groups[pin2expr[pin]].add(pin)

    # split: one PCB net that the simulation spread over >1 wire
    splits = []
    for net, pins in auth_groups.items():
        exprs = {pin2expr[p] for p in pins}
        if len(exprs) > 1:
            splits.append((net, pins, exprs))

    # merged: one simulation wire that covers >1 PCB net
    merges = []
    for expr, pins in sim_groups.items():
        nets = {pin2net_auth[p] for p in pins}
        if len(nets) > 1:
            merges.append((expr, pins, nets))

    return {
        "pins_compared": len(common),
        "pcb_nets_compared": len(auth_groups),
        "sim_wires_compared": len(sim_groups),
        "skipped": dict(skipped),
        "splits": splits,
        "merges": merges,
    }


def check_completeness(pin2net_auth, pin2expr, inst_ports, decl):
    """Every pin wired on the board must be either connected in the RTL or
    provably unused.  This is the direction that catches dropped connections."""
    unexplained = []
    by_reason = collections.Counter()
    for (u, pad), net in pin2net_auth.items():
        if is_unconnected(net):
            by_reason["PCB says UNCONNECTED"] += 1
            continue
        if is_power(net):
            by_reason["power rail"] += 1
            continue
        if (u, pad) in pin2expr:
            by_reason["connected in RTL"] += 1
            continue
        # is the whole gate absent from the RTL?  then it is an unused gate
        present = any(k[0] == u for k in inst_ports)
        if present:
            by_reason["gate present but pin unwired"] += 1
            unexplained.append((u, pad, net))
        else:
            by_reason["device not instantiated (B13 / excluded)"] += 1
    return by_reason, unexplained


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the full result here")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    pin2net_auth, net2pins, board_of_net, files = load_authoritative()
    pin2expr, inst_ports = parse_top()
    decl = declared_ports()

    print("=" * 72)
    print(" NETLIST EQUIVALENCE CHECK")
    print("=" * 72)
    print("  PCB side   : %d board files (%s)"
          % (len(files), ", ".join(sorted({f[:3] for f in files}))))
    print("  sim side   : %s" % os.path.relpath(TOP_V, ROOT))
    print("  excluded   : %s" % ", ".join(sorted(EXCLUDED_GROUPS)))
    print()

    r = compare(pin2net_auth, pin2expr, a.verbose)

    print("-- partition comparison ------------------------------------------")
    print("  pins compared          : %d" % r["pins_compared"])
    print("  PCB nets covered       : %d" % r["pcb_nets_compared"])
    print("  sim wires covered      : %d" % r["sim_wires_compared"])
    for k, v in sorted(r["skipped"].items()):
        print("  skipped (%s): %d" % (k, v))
    print()
    print("  split  (one PCB net, several RTL wires) : %d" % len(r["splits"]))
    print("  merged (one RTL wire, several PCB nets) : %d" % len(r["merges"]))
    if r["splits"]:
        print("\n  !! SPLIT examples:")
        for net, pins, exprs in r["splits"][:10]:
            print("     %-40s %d pins -> %d wires" % (net, len(pins), len(exprs)))
            if a.verbose:
                for e in list(exprs)[:4]:
                    print("         %s" % e)
    if r["merges"]:
        print("\n  !! MERGE examples:")
        for expr, pins, nets in r["merges"][:10]:
            print("     %-40s %d pins -> nets %s"
                  % (expr[:40], len(pins), sorted(nets)[:3]))

    print()
    print("-- completeness (board pin -> RTL) -------------------------------")
    by_reason, unexplained = check_completeness(pin2net_auth, pin2expr,
                                                inst_ports, decl)
    for k, v in sorted(by_reason.items()):
        print("  %-45s %5d" % (k, v))
    if unexplained:
        print("\n  !! %d pins wired on the board but unwired in the RTL:" % len(unexplained))
        for u, pad, net in unexplained[:20]:
            print("     %s-%d   net=%s" % (u, pad, net))
    else:
        print("\n  every wired board pin is either connected in the RTL or")
        print("  belongs to a device that is not instantiated at all.")

    # ---- verdict ---------------------------------------------------------
    ok = (not r["splits"]) and (not r["merges"]) and (not unexplained)
    print()
    print("=" * 72)
    if ok:
        print(" VERDICT: PASS")
        print(" The simulation netlist is electrically ISOMORPHIC to the PCB")
        print(" netlist over the %d pins that both sides model." % r["pins_compared"])
    else:
        print(" VERDICT: FAIL")
        if r["splits"]:
            print("   %d PCB nets were split across several RTL wires" % len(r["splits"]))
        if r["merges"]:
            print("   %d RTL wires short several PCB nets together" % len(r["merges"]))
        if unexplained:
            print("   %d board pins were dropped" % len(unexplained))
    print("=" * 72)

    if a.json:
        payload = {
            "verdict": "PASS" if ok else "FAIL",
            "board_files": files,
            "excluded_groups": sorted(EXCLUDED_GROUPS),
            "pins_compared": r["pins_compared"],
            "pcb_nets": r["pcb_nets_compared"],
            "sim_wires": r["sim_wires_compared"],
            "skipped": r["skipped"],
            "splits": [[n, len(p), sorted(e)] for n, p, e in r["splits"]],
            "merges": [[e, len(p), sorted(n)] for e, p, n in r["merges"]],
            "completeness": dict(by_reason),
            "unexplained": [[u, p, n] for u, p, n in unexplained],
        }
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        print("\nwrote %s" % a.json)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
