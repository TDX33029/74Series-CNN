# -*- coding: utf-8 -*-
"""Compare the 2026-12-06 parttypes against older authoritative exports.

The current EDA project carries a known class of wrong parttypes ("51 个错件",
AGENTS.md K-series).  Those wrong parttypes change *pin direction*, which
silently creates multi-driver nets in a structural simulation (measured
2026-12-06: RESET_N driven by four 74HC04 6Y outputs).

Authoritative older exports compared against:
  Simulation3/original_74CNN-BRD/*.net   (B01/B02/B03/B11/B12, 2026-12-01)
  Simulation3/B04..B12/*.net             (repaired re-exports, 2026-12-01)
  Simulation/final_sim_20261121/eda_export/boards/*.txt  (47-board set, 2026-11-21)

Board-name normalisation maps the new split-board names onto the old ones:
  B01A_SUPERVISOR_b1 -> B01_SUPERVISOR
  B03A_MEMORY_b2     -> B03-2_MEMORY
  B05A_POOL1_b2      -> B05A-2_POOL1
  B08A_FC1_b7        -> B08A-7_FC1
  B10A_ARGMAX_b2     -> B10A-2_ARGMAX
  B11A_BUSFAB_b2     -> B11A-2_BUSFAB
  B12A_HOSTIO_b3     -> B12A-3_HOSTIO
  B04R_CONV1-4       -> B04R_CONV1-4      (identical naming)

Output: Simulation4/work/parttype_mismatch.json
"""
import glob
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "Simulation3"))
from merge_export import parse_protel2  # noqa: E402

OUT = os.path.join(ROOT, "Simulation4", "work", "parttype_mismatch.json")

OLD_DIRS = [
    os.path.join(ROOT, "Simulation3", "original_74CNN-BRD"),
    os.path.join(ROOT, "Simulation3", "B04"),
    os.path.join(ROOT, "Simulation3", "B05"),
    os.path.join(ROOT, "Simulation3", "B06"),
    os.path.join(ROOT, "Simulation3", "B07"),
    os.path.join(ROOT, "Simulation3", "B08"),
    os.path.join(ROOT, "Simulation3", "B09"),
    os.path.join(ROOT, "Simulation3", "B10"),
    os.path.join(ROOT, "Simulation3", "B11"),
    os.path.join(ROOT, "Simulation3", "B12"),
    os.path.join(ROOT, "Simulation", "final_sim_20261121", "eda_export", "boards"),
]

LOGIC_TOK = ("74HC", "74HCT", "CD74", "27C512", "28C256", "6264", "62256")


def norm_new(board):
    """New split-board name -> old board stem (underscore form)."""
    b = board
    # B01A_SUPERVISOR_b1 -> B01_SUPERVISOR
    for pre in ("B01A_", "B02A_"):
        if b.startswith(pre):
            return b.split("_b")[0]
    # B03A_MEMORY_b2 -> B03-2_MEMORY
    if b.startswith("B03A_MEMORY_b"):
        n = b.rsplit("_b", 1)[1]
        return "B03-%s_MEMORY" % n
    # B04R_CONV1-4 -> B04R_CONV1-4
    if b.startswith("B04R_"):
        return b
    # B05A_POOL1_b2 -> B05A-2_POOL1 ; B07A_POOL2_b2 -> B07A-2_POOL2
    for grp, tag in (("B05A_POOL1_b", "B05A-%s_POOL1"), ("B07A_POOL2_b", "B07A-%s_POOL2"),
                     ("B06A_CONV2_b", "B06A-%s_CONV2"), ("B08A_FC1_b", "B08A-%s_FC1"),
                     ("B09A_FC2_b", "B09A-%s_FC2"), ("B10A_ARGMAX_b", "B10A-%s_ARGMAX"),
                     ("B11A_BUSFAB_b", "B11A-%s_BUSFAB"), ("B12A_HOSTIO_b", "B12A-%s_HOSTIO")):
        if b.startswith(grp):
            n = b.rsplit("_b", 1)[1]
            return tag % n
    return b


def norm_old(path):
    stem = os.path.basename(path)
    for ext in (".raw.net", ".PATCHED.net", ".net", ".txt"):
        if stem.endswith(ext):
            stem = stem[: -len(ext)]
            break
    return stem


def load_old():
    """old stem -> {ref: parttype}"""
    table = {}
    for d in OLD_DIRS:
        if not os.path.isdir(d):
            continue
        for path in sorted(glob.glob(os.path.join(d, "*.net"))
                           + glob.glob(os.path.join(d, "*.txt"))):
            stem = norm_old(path)
            if stem.endswith(".raw") or stem.endswith(".PATCHED"):
                continue
            try:
                bc, bn = parse_protel2(path)
            except Exception:
                continue
            if not bc:
                continue
            # later dirs (repaired re-exports, 11-21 set) win: they are newer
            table[stem] = {r: (c.get("parttype") or "") for r, c in bc.items()}
    return table


def main():
    merged = json.load(open(os.path.join(ROOT, "Simulation4", "work", "merged_72.json"),
                            encoding="utf-8"))
    old = load_old()
    print("old export stems: %d" % len(old))

    mism = []
    no_old = []
    checked = 0
    for key, c in sorted(merged["comps"].items()):
        pt = (c.get("parttype") or "").upper()
        if not any(t in pt for t in LOGIC_TOK):
            continue
        board = c["board"]
        ref = c["ref"]
        stem = norm_new(board)
        tab = old.get(stem)
        if not tab:
            no_old.append([board, ref, c["parttype"], stem])
            continue
        oldpt = tab.get(ref)
        if oldpt is None:
            no_old.append([board, ref, c["parttype"], stem])
            continue
        checked += 1
        if oldpt.strip().upper() != pt.strip():
            mism.append({
                "board": board, "ref": ref, "new": c["parttype"],
                "old": oldpt, "old_stem": stem,
            })

    summary = defaultdict(int)
    for m in mism:
        summary[(m["old"], m["new"])] += 1

    out = {"checked": checked, "mismatch": mism, "no_old_record": no_old,
           "summary": {("%s -> %s" % k): v for k, v in
                       sorted(summary.items(), key=lambda x: -x[1])}}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("logic devices checked against old exports: %d" % checked)
    print("parttype mismatches: %d" % len(mism))
    print("no old record: %d" % len(no_old))
    print("\nmismatch classes (old -> new):")
    for k, v in out["summary"].items():
        print("  %-34s %d" % (k, v))
    print("\nfirst 30 mismatches:")
    for m in mism[:30]:
        print("  %-20s %-7s %-18s -> %s" % (m["board"], m["ref"], m["old"], m["new"]))
    print("\nwrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
