# -*- coding: utf-8 -*-
"""Rebuild an authoritative parttype table and emit a correction map.

Why: the split-rebuild exports (2026-11-30 onward) carry a known class of wrong
parttypes -- AGENTS.md / CURRENT_NETLIST_JOINT_SIM_STATUS.txt records
"51 个 parttype 错件 ... B05A-2 八个 08/02 器件页面符号仍为 04".
A parttype that is off by one gate family flips pin *direction*, so a
structural simulation sees several outputs shorted together (measured: RESET_N
driven by four 74HC04 6Y pins; B05A-2 LAST_ROW by two outputs of one chip).

Authority order for a given (board, ref):
  1. Simulation/final_sim_20261121/eda_export/boards/*.txt  (2026-11-21,
     the set that produced the accepted 16-vector simulation)
  2. Simulation3/original_74CNN-BRD/*.net                    (B01/B02/B03/B11/B12)
  3. Simulation3/B04..B12/*.net                              (repaired re-exports)

Every difference is reported; nothing is applied silently.

Output: Simulation4/work/parttype_fix.json
{
  "checked": N,
  "fixes":   [{"board","ref","new","authority","authority_src"}],
  "unknown": [{"board","ref","parttype"}]      # no authority record at all
}
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "Simulation3"))
from merge_export import parse_protel2  # noqa: E402

OUT = os.path.join(ROOT, "Simulation4", "work", "parttype_fix.json")

# ordered: earliest wins
AUTHORITY = [
    os.path.join(ROOT, "Simulation", "final_sim_20261121", "eda_export", "boards"),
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
]

LOGIC_TOK = ("74HC", "74HCT", "CD74", "27C512", "28C256", "6264", "62256")


def module_of_board(board):
    if board.startswith("B01A"):
        return "B01"
    if board.startswith("B02A"):
        return "B02"
    if board.startswith("B03A"):
        return "B03"
    if board.startswith("B04R"):
        return "B04"
    return board[:3]


def norm_new(board):
    for pre in ("B01A_", "B02A_"):
        if board.startswith(pre):
            return board.split("_b")[0]
    if board.startswith("B03A_MEMORY_b"):
        return "B03-%s_MEMORY" % board.rsplit("_b", 1)[1]
    if board.startswith("B04R_"):
        return board
    for grp, tag in (("B05A_POOL1_b", "B05A-%s_POOL1"),
                     ("B06A_CONV2_b", "B06A-%s_CONV2"),
                     ("B07A_POOL2_b", "B07A-%s_POOL2"),
                     ("B08A_FC1_b", "B08A-%s_FC1"),
                     ("B09A_FC2_b", "B09A-%s_FC2"),
                     ("B10A_ARGMAX_b", "B10A-%s_ARGMAX"),
                     ("B11A_BUSFAB_b", "B11A-%s_BUSFAB"),
                     ("B12A_HOSTIO_b", "B12A-%s_HOSTIO")):
        if board.startswith(grp):
            return tag % board.rsplit("_b", 1)[1]
    return board


def stem_of(path):
    base = os.path.basename(path)
    for ext in (".raw.net", ".PATCHED.net", ".net", ".txt"):
        if base.endswith(ext):
            return base[: -len(ext)]
    return base


def module_of_stem(stem):
    """Old export stem -> module key.  Splitting happens *inside* a module, so
    a designator like U9014 keeps its identity across B08-1..B08-6."""
    for pre in ("B01", "B02", "B03", "B04", "B05", "B06", "B07",
                "B08", "B09", "B10", "B11", "B12", "B13"):
        if stem.startswith(pre):
            return pre
    return stem


def load_authority():
    """(module, ref) -> (parttype, source); earliest dir wins.

    Keyed by module, not by board file: the new boards b1..bN are slices of the
    old single board per module, and designators are preserved across the split.
    Logic designators are unique per module in the authoritative exports (only
    LED/Q/R passives collide), so this recovers every logic parttype.
    """
    table = {}
    for d in AUTHORITY:
        if not os.path.isdir(d):
            continue
        src = os.path.basename(os.path.dirname(d)) or os.path.basename(d)
        for path in sorted(glob.glob(os.path.join(d, "*.net"))
                           + glob.glob(os.path.join(d, "*.txt"))):
            stem = stem_of(path)
            if stem.endswith(".raw") or stem.endswith(".PATCHED"):
                continue
            mod = module_of_stem(stem)
            try:
                bc, bn = parse_protel2(path)
            except Exception:
                continue
            if not bc:
                continue
            for ref, c in bc.items():
                key = (mod, ref)
                if key in table:
                    continue          # earlier dir already answered
                table[key] = (c.get("parttype") or "", src)
    return table


def main():
    merged = json.load(open(os.path.join(ROOT, "Simulation4", "work", "merged_72.json"),
                            encoding="utf-8"))
    auth = load_authority()
    print("authority records: %d" % len(auth))

    fixes, unknown, same = [], [], 0
    for key, c in sorted(merged["comps"].items()):
        pt = (c.get("parttype") or "").upper()
        if not any(t in pt for t in LOGIC_TOK):
            continue
        board, ref = c["board"], c["ref"]
        mod = module_of_board(board)
        got = auth.get((mod, ref))
        if got is None:
            unknown.append({"board": board, "ref": ref, "parttype": c["parttype"]})
            continue
        want, src = got
        if want.strip().upper() == pt.strip():
            same += 1
        else:
            fixes.append({"board": board, "ref": ref, "new": c["parttype"],
                          "authority": want, "authority_src": src})

    out = {"checked": same + len(fixes), "fixes": fixes, "unknown": unknown}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("logic devices: %d matched, %d differ, %d without authority record"
          % (same, len(fixes), len(unknown)))
    if fixes:
        print("\nparttype corrections (new -> authority):")
        for f in fixes:
            print("  %-20s %-7s %-16s -> %-16s [%s]"
                  % (f["board"], f["ref"], f["new"], f["authority"],
                     f["authority_src"]))
    print("\nwrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
