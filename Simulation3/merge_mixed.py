# -*- coding: utf-8 -*-
"""Mixed model: strict new B04..B10 + old B11..B13 reference netlists.

The old files are the 2026-11-21 system netlists. They are logically the same
as the new B11..B13 (old $ nets == new AUTO_ nets, new adds only 50 SPARE
30p-connector nets); they are included because the user may keep the old
B11..B13 boards for the joint simulation.
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from merge_export import parse_protel2, netlist_path

NEW = ["B04", "B05", "B06", "B07", "B08", "B09", "B10"]
OLD = ["B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO",
       "B12-3_HOSTIO", "B13_LUT_REF"]


def main():
    files = []
    for m in NEW:
        d = os.path.join(HERE, m)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".net") and not fn.endswith(".raw.net") and not fn.endswith(".PATCHED.net"):
                b = fn[:-4]
                files.append((m, b, netlist_path(m, b)))
    for b in OLD:
        files.append(("OLD", b, os.path.join(HERE, "old_B11_B13_reference", b + ".net")))

    comps, nets, pin_net = {}, {}, {}
    for module, board, path in files:
        bc, bn = parse_protel2(path)
        modname = board[:3] if module == "OLD" else module
        for ref, rec in bc.items():
            q = "%s|%s" % (board, ref)
            if q in comps:
                raise SystemExit("duplicate %s" % q)
            comps[q] = dict(rec, board=board, module=modname, ref=ref)
        for name, pins in bn.items():
            key = ("%s::%s" % (board, name)) if name.startswith(("$", "AUTO_")) else ("G::" + name)
            for r, p in pins:
                q = "%s|%s.%s" % (board, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s" % q)
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    bare = Counter(k.split("|", 1)[1] for k in comps)
    out = {
        "meta": {"source": "Simulation3 B04..B10 + old B11..B13 reference",
                 "boards": len(files), "new_modules": NEW, "old_boards": OLD},
        "comps": comps,
        "dup_refs": sorted(r for r, c in bare.items() if c > 1),
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
    }
    path = os.path.join(HERE, "merged_b04_b10_oldB11B13.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("boards %d comps %d nets %d pins %d missing_pt %d" %
          (len(files), len(comps), len(nets), len(pin_net),
           sum(1 for v in comps.values() if not v["parttype"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
