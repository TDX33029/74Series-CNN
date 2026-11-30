# -*- coding: utf-8 -*-
"""Backplane slot tables: new 19-card system vs keeping old B11..B13."""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = os.path.join(os.path.dirname(HERE), "tools", "split_rebuild_20261126")
AUTH = os.path.join(SPLIT, ".work", "auth")
sys.path.insert(0, HERE)
from merge_export import parse_protel2

MODULES = [("B04R_CONV1", "B04", 11), ("B05A_POOL1", "B05", 4), ("B06A_CONV2", "B06", 10),
           ("B07A_POOL2", "B07", 4), ("B08A_FC1", "B08", 12), ("B09A_FC2", "B09", 12),
           ("B10A_ARGMAX", "B10", 4)]
OLD = [("B11-1_BUSFAB", "J21001"), ("B11-2_BUSFAB", "J21002"),
       ("B12-1_HOSTIO", "J21101"), ("B12-2_HOSTIO", "J21102"), ("B12-3_HOSTIO", "J21103")]


def main():
    meta = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    ext = {h["ref"]: h for h in json.load(open(os.path.join(AUTH, "ext_headers.json"), encoding="utf-8"))["headers"]}
    b04 = {b["board"]: b["pinmap"] for b in json.load(open(os.path.join(AUTH, "B04R_connmap.json"), encoding="utf-8"))["boards"]}
    rows = []
    for group, module, n in MODULES:
        for i, bname in enumerate(meta[group]["boards"], 1):
            if module == "B04":
                pm = b04[i]
                rows.append({"slot_type": "new", "module": module, "board": bname, "header": "J1",
                             "pins": len(pm), "nets": len(set(v for v in pm.values() if v))})
            else:
                for ref, h in ext.items():
                    if h["group"] == group and h["board"] == i:
                        rows.append({"slot_type": "new", "module": module, "board": bname, "header": ref,
                                     "pins": len(h["pins"]), "nets": len(set(h["pins"].values()))})
                        break
    for ref, h in ext.items():
        if h["group"] in ("B11A_BUSFAB", "B12A_HOSTIO"):
            bname = {"B11A_BUSFAB": "B11A-%d_BUSFAB", "B12A_HOSTIO": "B12A-%d_HOSTIO"}[h["group"]] % h["board"]
            rows.append({"slot_type": "new", "module": "B11" if h["group"].startswith("B11") else "B12",
                         "board": bname, "header": ref, "pins": len(h["pins"]),
                         "nets": len(set(h["pins"].values()))})

    old_rows = []
    for b, ref in OLD:
        path = os.path.join(HERE, "old_B11_B13_reference", b + ".net")
        pm = {}
        for net, pins in parse_protel2(path)[1].items():
            for r, p in pins:
                if r == ref:
                    pm[str(p)] = net
        old_rows.append({"slot_type": "old", "module": b[:3], "board": b, "header": ref,
                         "pins": len(pm), "nets": len(set(pm.values()))})

    os.makedirs(os.path.join(HERE, "connectivity"), exist_ok=True)
    for name, rr in [("BACKPLANE_SLOTS_NEW.csv", rows), ("BACKPLANE_SLOTS_OLD_B11B13.csv", old_rows)]:
        with open(os.path.join(HERE, "connectivity", name), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
            w.writeheader()
            w.writerows(rr)

    audit = []
    for r in rows:
        if r["module"] == "B04":
            pm = b04[int(r["board"].rsplit("-", 1)[1])]
            pm = {str(k): v for k, v in pm.items()}
        else:
            pm = ext[r["header"]]["pins"]
        power = [p for p, n in pm.items() if n in ("GND", "+5V", "+VLED")]
        nonstd = [p + ":" + pm[p] for p in sorted(pm, key=int)
                  if int(p) <= 10 and pm[p] not in ("GND", "+5V", "+VLED")]
        audit.append({"module": r["module"], "board": r["board"], "header": r["header"],
                      "defined_pins": len(pm), "power_pins": len(power),
                      "power_positions": ";".join(sorted(power, key=int)),
                      "nonstandard_pins_1_10": ";".join(nonstd)})
    with open(os.path.join(HERE, "connectivity", "HEADER_POWER_AUDIT.csv"),
              "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(audit[0].keys()))
        w.writeheader()
        w.writerows(audit)

    print("new slots", len(rows), "old B11-B13 slots", len(old_rows), "audit", len(audit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
