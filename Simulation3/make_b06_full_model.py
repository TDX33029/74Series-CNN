# -*- coding: utf-8 -*-
"""Rebuild the joint model with the *full* B06 source group.

The 2026-11-30 split build for B06A_CONV2 omitted source board B06-5_CONV2
(111 devices / 28 logic ICs, including the C2 output-channel counter U8001 and
comparator U8002).  That omission was already documented in
reconcile/accept_merged_sch.py (M10) and explains why C2 never reaches OC_LAST
and why all logits are zero.

This script replaces the ten split B06A boards with the seven original B06
boards from B06A_CONV2_model.json, keeping every global net name unchanged.
It is a simulation-side repair only; the EDA B06A group still needs the same
missing devices restored before B06 PCB routing.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CUR = os.path.join(HERE, "merged_joint_current.json")
B06 = os.path.join(HERE, "..", "tools", "split_rebuild_20261126", ".work", "auth", "B06A_CONV2_model.json")
DST = os.path.join(HERE, "merged_joint_full.json")


def netkey(name):
    return "G::" + name


def main():
    cur = json.load(open(CUR, encoding="utf-8"))
    b06 = json.load(open(B06, encoding="utf-8"))
    partmap = json.load(open(os.path.join(HERE, "b06_parttypes.json"), encoding="utf-8"))
    current_by_ref = {}
    for k, c in cur["comps"].items():
        if k.startswith("B06A-"):
            current_by_ref.setdefault(c["ref"], c["parttype"])

    comps = {k: v for k, v in cur["comps"].items() if not k.startswith("B06A-")}
    pins = {k: v for k, v in cur["pins"].items() if not k.startswith("B06A-")}

    # source model: device index -> (board, ref, parttype)
    devs = b06["devices"]
    # add components
    for d in devs:
        key = d["board"] + "|" + d["ref"]
        pt = partmap.get(key) or current_by_ref.get(d["ref"]) or d.get("name") or d.get("cname")
        if not pt and d.get("kind") == "IC":
            raise SystemExit("no parttype for " + key)
        comps[key] = {
            "parttype": pt,
            "footprint": d.get("fp"),
            "board": d["board"],
            "module": "B06",
            "ref": d["ref"],
        }
    # add pins from global net table
    for net, plist in b06["nets"].items():
        nk = netkey(net)
        for idx, pin in plist:
            d = devs[idx]
            key = d["board"] + "|" + d["ref"] + "." + str(pin)
            pins[key] = nk

    # rebuild nets from pins (drop stale empty entries)
    nets = {}
    for pk, nk in pins.items():
        nets.setdefault(nk, []).append(pk)
    for nk in nets:
        nets[nk].sort()

    # board counts
    import collections
    bc = collections.Counter(k.split("|")[0] for k in comps)
    print("comps", len(comps), "pins", len(pins), "nets", len(nets), "boards", len(bc))
    for b in sorted(bc):
        if b.startswith("B06"):
            print(" ", b, bc[b])
    meta = dict(cur.get("meta", {}))
    meta["b06_repair"] = "B06A 10 split boards replaced by B06-1..B06-7 source model (incl B06-5, 111 devices)"
    out = {"meta": meta, "comps": comps, "pins": pins, "nets": nets, "dup_refs": []}
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("->", DST)


if __name__ == "__main__":
    main()
