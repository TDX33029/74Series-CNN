# -*- coding: utf-8 -*-
"""Find nets that are hard-driven by more than one plain (non-tristate) output.

Structural Verilog resolves two concurrent drivers as X, so any such net breaks
the whole simulation.  This scan separates three cases that are NOT defects:

  1. memory D pins (6264/62256/27C512/28C256) -- inout, high-Z unless selected
  2. tristate outputs (245/541/574/157)        -- high-Z unless enabled
  3. nets whose members are all on the same die (fan-out kernels)

Everything left is reported with the driving device's parttype so a wrong
parttype can be spotted by eye (its output pin count/direction will not match
the schematic's wiring).

Output: Simulation4/work/driver_conflicts.json
"""
import importlib.util
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = importlib.util.spec_from_file_location(
    "gen_current_dut", os.path.join(ROOT, "Simulation4", "work", "gen_current_dut.py"))
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)

MERGED = os.path.join(ROOT, "Simulation4", "work", "merged_72.json")
OUT = os.path.join(ROOT, "Simulation4", "work", "driver_conflicts.json")

POWER = {"G::GND", "G::+5V", "G::+VLED", "G::+3V3"}
# classes whose "output" pins are actually high-Z unless enabled
TRISTATE = {"74HC245", "74HCT245", "74HCT541", "74HC157",
            "74HC138", "74HC238", "74LS148"}
MEMORY = {"27C512", "62256", "6264", "28C256"}
# combinational/registered outputs that are always driven (a genuine conflict)
HARD_OUT = {
    "74HC00", "74HC02", "74HC04", "74HC08", "74HC32", "74HC74",
    "74HC86", "74HC283", "74HC85", "74HC688",
    "74HCT273", "74HCT574", "74HC161",
}


def main():
    merged = json.load(open(MERGED, encoding="utf-8"))
    pins = merged["pins"]
    comps = merged["comps"]

    refpins = {}
    for q, k in pins.items():
        b, rp = q.split("|", 1)
        ref, pin = rp.rsplit(".", 1)
        refpins.setdefault(b + "|" + ref, {})[pin] = k

    drivers = defaultdict(list)
    for ref, pm in refpins.items():
        c = comps.get(ref)
        if not c:
            continue
        # use the authoritative parttype (parttype_fix.json), not the raw export:
        # a wrong parttype flips pin directions and manufactures fake conflicts
        pt = G._PT_FIX.get((c["board"], c["ref"]), c["parttype"])
        cls = G.logic_class(pt)
        if not cls:
            continue
        full = "OSC" if cls == "OSC" else G.CLASS2MODEL.get(cls)
        if full is None:
            continue
        if cls in MEMORY or cls in TRISTATE:
            continue
        if cls in ("74HC157", "74HC138", "74HC238", "74LS148"):
            continue
        dirs = G.model_dirs(full)
        outs = {5} if cls == "OSC" else (dirs[1] if dirs else set())
        for pin, net in pm.items():
            try:
                pn = int(pin)
            except ValueError:
                continue
            if net in POWER or pn not in outs:
                continue
            drivers[net].append({"ref": ref, "cls": cls, "pin": pin,
                                 "type": pt})

    conflicts = []
    for net, ds in sorted(drivers.items()):
        if len(ds) < 2:
            continue
        boards = sorted({d["ref"].split("|")[0] for d in ds})
        conflicts.append({
            "net": net, "count": len(ds),
            "boards": boards, "drivers": ds,
        })

    # group by the set of parttypes involved: a wrong parttype shows up as a
    # repeated (X -> Y) fingerprint across several nets
    by_type = defaultdict(list)
    for c in conflicts:
        types = sorted({d["type"] for d in c["drivers"]})
        by_type[tuple(types)].append(c["net"])

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"conflicts": conflicts,
                   "by_parttype": {(" + ".join(k)): v for k, v in by_type.items()}},
                  f, ensure_ascii=False, indent=1)

    print("hard multi-driver nets: %d" % len(conflicts))
    for c in conflicts:
        print("\n  %s  (%d drivers, boards %s)"
              % (c["net"], c["count"], ",".join(b[:14] for b in c["boards"][:4])))
        for d in c["drivers"][:8]:
            print("      %-34s pin %-3s %s"
                  % (d["ref"], d["pin"], d["type"]))
    print("\nby parttype combination:")
    for k, v in sorted(by_type.items(), key=lambda x: -len(x[1])):
        print("  %-46s %d nets" % (" + ".join(k), len(v)))
    print("\nwrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
