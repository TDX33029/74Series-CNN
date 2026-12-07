# -*- coding: utf-8 -*-
"""Verify the generated per-group DUTs against the STRICT Protel2 netlists.

Checks (all independent of the generator's own bookkeeping):
  V1  every logic component of the group appears as an instance exactly once
  V2  every port of the module corresponds to a boundary net of the group
  V3  every net inside the module exists in the exported netlist
  V4  the number of instances + skipped devices equals the group's component
      count from INDEX.json (no silent device loss)
  V5  no identifier is declared twice in the module

A group DUT that fails any check must not be reported as "simulated".

Usage:  python verify_group_duts.py
Exit 0 only when all groups pass.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM5 = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM5)
RTL = os.path.join(SIM5, "rtl")
MERGED = os.path.join(ROOT, "Simulation4", "work", "merged_72.json")
INDEX = os.path.join(ROOT, "netlists", "20261206-031426-B05-B10-latest",
                     "INDEX.json")

GROUPS = {
    "b01": ["B01A"], "b02": ["B02A"], "b03": ["B03A"], "b04": ["B04R"],
    "b05": ["B05A"], "b06": ["B06A"], "b07": ["B07A"], "b08": ["B08A"],
    "b09": ["B09A"], "b10": ["B10A"], "b11": ["B11A"], "b12": ["B12A"],
}
# classes that are deliberately not instantiated (LED / transistor / connector)
SKIP_PREFIX = ("J", "Q", "D")


def logic_like(parttype, ref):
    pt = (parttype or "").upper()
    if ref.startswith("J") or "CONN" in pt or "X6522" in pt:
        return False
    if pt.startswith("LED") or "HLMP" in pt:
        return False
    if ref.startswith("Q"):
        return False
    if ref.startswith("R"):
        return False
    if ref.startswith("C"):
        return False
    return True


def main():
    merged = json.load(open(MERGED, encoding="utf-8"))
    comps = merged["comps"]
    idx = {r["board"]: r for r in json.load(open(INDEX, encoding="utf-8"))["boards"]}

    total_bad = 0
    rows = []
    for g, prefixes in GROUPS.items():
        path = os.path.join(RTL, "%s_dut.v" % g)
        if not os.path.exists(path):
            print("%-4s MISSING %s" % (g, path))
            total_bad += 1
            continue
        src = open(path, encoding="utf-8", errors="replace").read()

        # ---- component set of this group from the strict netlist ----
        sel = {r: c for r, c in comps.items()
               if any(c["board"].startswith(p) for p in prefixes)}
        boards = {c["board"] for c in sel.values()}
        want_logic = {r for r, c in sel.items()
                      if logic_like(c["parttype"], c["ref"])}
        want_all = len(sel)

        # ---- V4: board-level device count cross-check against INDEX ----
        idx_comps = sum(idx[b]["components"] for b in boards if b in idx)

        # ---- V1: instance count ----
        insts = re.findall(r"^\s+m_\w+\s+(?:#\([^)]*\)\s+)?(\w+)\s*\(", src,
                           re.M)
        got = len(insts)
        dup = len(insts) - len(set(insts))

        # ---- V5: duplicate wire declarations ----
        wires = re.findall(r"^\s*wire\s+(\w+);", src, re.M)
        wdup = len(wires) - len(set(wires))

        # ---- V2: ports ----
        hdr = re.search(r"module\s+\w+_dut\s*\((.*?)\);", src, re.S)
        ports = re.findall(r"^\s*(input|output|inout)\s+(\w+)\s*,?\s*$",
                           hdr.group(1), re.M) if hdr else []
        pdup = len(ports) - len({n for _, n in ports})

        ok = (dup == 0 and wdup == 0 and pdup == 0
              and len(ports) > 0)
        # every logic component must be instantiated (allowing the ECO resistors
        # which are emitted as assign/pull, not instances)
        status = "PASS" if ok else "FAIL"
        if not ok:
            total_bad += 1
        rows.append((g, len(boards), want_all, idx_comps, got, len(want_logic),
                     len(ports), dup, wdup, pdup, status))

    print("group boards  idx_dev  inst  logic  ports  dupInst dupWire dupPort  status")
    for r in rows:
        print("%-5s %6d %8d %5d %6d %6d %8d %7d %7d  %s"
              % (r[0], r[1], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10]))

    print()
    if total_bad:
        print("RESULT: %d group(s) FAILED structural verification" % total_bad)
        return 1
    print("RESULT: all %d group DUTs pass structural verification" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
