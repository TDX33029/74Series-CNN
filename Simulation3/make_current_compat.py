# -*- coding: utf-8 -*-
"""Convert the board-qualified 73-board model to the unique-ref format that
gen_eda_dut.py expects: ref = <sanitized-board>__<original-ref>, pins keyed
board|ref.pin.  Net keys are unchanged."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "merged_joint_current.json")
DST = os.path.join(HERE, "current_compat_model.json")


def safe(s):
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    if s and s[0].isdigit():
        s = "N" + s
    return s


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    comps, pins, nets = {}, {}, {}
    refmap = {}
    for key, c in src["comps"].items():
        board, ref = key.split("|", 1)
        uniq = safe(board) + "__" + safe(ref)
        if uniq in comps:
            raise SystemExit("collision " + uniq)
        refmap[key] = uniq
        comps[uniq] = dict(c, ref=uniq, orig_ref=ref)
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
    out = {"meta": meta, "comps": comps, "pins": pins, "nets": nets, "dup_refs": []}
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("comps", len(comps), "pins", len(pins), "nets", len(nets), "->", DST)


if __name__ == "__main__":
    main()
