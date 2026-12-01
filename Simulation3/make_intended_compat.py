# -*- coding: utf-8 -*-
"""Build a unique-ref compatibility model with the *intended* logic part types.

The current EDA schematics contain 51 logic devices whose library part number
differs from the pre-split design (mostly 74HC08/74HC02 rendered as 74HC04).
Their pin numbers and wire connectivity are still the intended ones, so the
electrical netlist can be simulated after restoring the part type.  This script
does NOT touch the EDA project; it produces the model used for functional
verification only.
"""
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "merged_joint_current.json")
FIX = os.path.join(HERE, "verification_20261201", "parttype_mismatches.csv")
DST = os.path.join(HERE, "current_compat_intended.json")


def safe(s):
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    if s and s[0].isdigit():
        s = "N" + s
    return s


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    fix = {}
    for row in csv.DictReader(open(FIX, encoding="utf-8")):
        fix[row["board_ref"]] = row["old_parttype"]

    comps, pins, nets = {}, {}, {}
    refmap = {}
    changed = 0
    for key, c in src["comps"].items():
        board, ref = key.split("|", 1)
        uniq = safe(board) + "__" + safe(ref)
        if uniq in comps:
            raise SystemExit("collision " + uniq)
        refmap[key] = uniq
        newc = dict(c, ref=uniq, orig_ref=ref)
        if key in fix:
            newc["eda_parttype"] = c["parttype"]
            newc["parttype"] = fix[key]
            changed += 1
        comps[uniq] = newc
    for key, net in src["pins"].items():
        board, rp = key.split("|", 1)
        ref, pin = rp.rsplit(".", 1)
        uniq = refmap[board + "|" + ref]
        pins[board + "|" + uniq + "." + pin] = net
    for net, plist in src["nets"].items():
        out = []
        for key in plist:
            board, rp = key.split("|", 1)
            ref, pin = rp.rsplit(".", 1)
            out.append(board + "|" + refmap[board + "|" + ref] + "." + pin)
        nets[net] = sorted(out)
    meta = dict(src["meta"])
    meta["compat"] = "unique ref=<board>__<ref>; pins board|ref.pin"
    meta["parttype_fix"] = "verification_20261201/parttype_mismatches.csv"
    meta["parttype_fix_count"] = changed
    out = {"meta": meta, "comps": comps, "pins": pins, "nets": nets, "dup_refs": []}
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("comps", len(comps), "pins", len(pins), "nets", len(nets),
          "parttype_fix", changed, "->", DST)


if __name__ == "__main__":
    main()
