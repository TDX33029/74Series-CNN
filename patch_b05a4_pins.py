# -*- coding: utf-8 -*-
"""Restore pin connections for the ten B05A-4_POOL1 output-stage ICs that
were rendered with zero pins (U5010..U5015, U5026..U5028, U13001).

The source B05-2_POOL1 model still carries the intended net list.  This patch
copies those pins into the current compatibility model, remapping the source
board name to B05A-4_POOL1.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CUR = os.path.join(HERE, "Simulation3", "current_full_compat_patch1.json")
SRC = os.path.join(HERE, "tools", "split_rebuild_20261126", ".work", "auth", "B05A_POOL1_model.json")
DST = os.path.join(HERE, "Simulation3", "current_full_compat_patch2.json")

REFS = {"U5010", "U5011", "U5012", "U5013", "U5014", "U5015",
        "U5026", "U5027", "U5028", "U13001"}
SRC_BOARD = "B05-2_POOL1"
DST_BOARD = "B05A-4_POOL1"


def main():
    cur = json.load(open(CUR, encoding="utf-8"))
    src = json.load(open(SRC, encoding="utf-8"))
    pins = cur["pins"]
    devs = src["devices"]
    # source pin table: ref -> {pin: netname}
    sp = {}
    for net, plist in src["nets"].items():
        for idx, pin in plist:
            d = devs[idx]
            if d["board"] == SRC_BOARD and d["ref"] in REFS:
                sp.setdefault(d["ref"], {})[str(pin)] = "G::" + net
    comps = {}
    for k, v in cur["comps"].items():
        if v.get("board") == DST_BOARD:
            comps[v["orig_ref"]] = k
    added = 0
    for ref in sorted(REFS):
        if ref not in comps:
            raise SystemExit("missing current comp " + ref)
        uniq = comps[ref]
        for pin, net in sp.get(ref, {}).items():
            key = DST_BOARD + "|" + uniq + "." + pin
            if key not in pins:
                pins[key] = net
                added += 1
    nets = {}
    for pk, nk in pins.items():
        nets.setdefault(nk, []).append(pk)
    for nk in nets:
        nets[nk].sort()
    cur["nets"] = nets
    cur.setdefault("meta", {})["b05a4_pin_restore"] = added
    json.dump(cur, open(DST, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print("added pins", added, "total pins", len(pins), "nets", len(nets), "->", DST)
    for ref in sorted(REFS):
        print(ref, len(sp.get(ref, {})))


if __name__ == "__main__":
    main()
