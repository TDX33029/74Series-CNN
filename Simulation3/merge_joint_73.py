# -*- coding: utf-8 -*-
"""Joint model: new B04..B10 (53 boards) + original B01..B03/B11..B13 (16 boards).

This is the "old B11..B13" variant: the new B11/B12/B13 are intentionally NOT
included, because the six old B11..B13 boards replace them. The old B01..B03
boards are added as extra cards.

Rules:
- global net names merge across boards;
- $... and AUTO_... are board-local;
- component/pin key is board|ref.pin.
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from merge_export import parse_protel2, netlist_path

NEW = ["B04", "B05", "B06", "B07", "B08", "B09", "B10"]
OLD = [
    "B01_SUPERVISOR", "B02_TIMING",
    *[f"B03-{i}_MEMORY" for i in range(1, 9)],
    "B11-1_BUSFAB", "B11-2_BUSFAB",
    "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO",
    "B13_LUT_REF",
]


def main():
    files = []
    for m in NEW:
        d = os.path.join(HERE, m)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".net") and not fn.endswith(".raw.net") and not fn.endswith(".PATCHED.net"):
                b = fn[:-4]
                files.append((m, b, netlist_path(m, b)))
    for b in OLD:
        files.append((b.split("_")[0].split("-")[0], b, os.path.join(HERE, "original_74CNN-BRD", b + ".net")))

    comps, nets, pin_net = {}, {}, {}
    for module, board, path in files:
        bc, bn = parse_protel2(path)
        modname = board[:3] if board.startswith(("B01", "B02", "B03", "B11", "B12", "B13")) else module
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
                    raise SystemExit("pin on two nets: %s %s %s" % (q, pin_net[q], key))
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    bare = Counter(k.split("|", 1)[1] for k in comps)
    out = {
        "meta": {
            "source": "Simulation3 new B04..B10 + original B01..B03/B11..B13",
            "boards": len(files),
            "new_modules": NEW,
            "old_boards": OLD,
            "rule": "global nets merge; $/AUTO_ board-local; key board|ref.pin",
        },
        "comps": comps,
        "dup_refs": sorted(r for r, c in bare.items() if c > 1),
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
    }
    path = os.path.join(HERE, "merged_joint_73.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("boards %d comps %d nets %d pins %d missing_pt %d dup_refs %d" %
          (len(files), len(comps), len(nets), len(pin_net),
           sum(1 for v in comps.values() if not v["parttype"]), len(out["dup_refs"])))
    print("global nets", sum(1 for k in nets if k.startswith("G::")),
          "local nets", sum(1 for k in nets if not k.startswith("G::")))


if __name__ == "__main__":
    main()
