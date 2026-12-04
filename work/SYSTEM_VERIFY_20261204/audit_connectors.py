# -*- coding: utf-8 -*-
"""Strict connector audit from fresh EDA export: roles, uniqueness, schematic-vs-PCB."""
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(ROOT))
sys.path.insert(0, ROOT)
from analyze_system import boards_for, load, PROJECTS

POWER = ("GND", "+5V", "+VLED")
SKIP_PREFIX = ("SPARE", "$", "AUTO_")


def role(net):
    if not net:
        return "empty"
    if net in POWER:
        return "power"
    if net.startswith(SKIP_PREFIX):
        return "spare"
    return "signal"


def conn_roles(pins):
    c = Counter(role(n) for n in pins.values())
    return dict(c)


def pcb_connectors():
    rows = json.load(open(os.path.join(ROOT, "connector_pads_fresh.json"), encoding="utf-8"))
    out = {}
    for r in rows:
        out[r["board"]] = {c["designator"]: c for c in r["connectors"]}
    return out


def main():
    pcb = pcb_connectors()
    sch = {}
    for group, module, board, path in boards_for():
        comps, nets, pinmap = load(path)
        sch[board] = pinmap

    # 1. schematic vs PCB non-empty pins
    mismatches = []
    for board, conns in pcb.items():
        for ref, c in conns.items():
            pm_pcb = {str(p["n"]): (p["net"] or "") for p in c["pads"]}
            pm_sch = sch.get(board, {}).get(ref, {})
            bad = []
            for k, net in pm_pcb.items():
                if not net:
                    continue
                if pm_sch.get(k) != net:
                    bad.append((k, pm_sch.get(k), net))
            # schematic pins not on PCB (excluding pins whose PCB pad is empty)
            extra = [(k, v) for k, v in pm_sch.items() if k not in pm_pcb]
            if bad or extra:
                mismatches.append({"board": board, "ref": ref, "bad": bad[:20],
                                   "sch_pins_not_pcb": extra[:20], "pcb_pins": len(pm_pcb), "sch_pins": len(pm_sch)})

    # 2. each 60p connector role count
    roles = []
    for board, pinmap in sch.items():
        for ref, pins in pinmap.items():
            if not ref.startswith("J") or len(pins) != 60:
                continue
            roles.append({"board": board, "ref": ref, "roles": conn_roles(pins)})

    # 3. effective 30p seams: J3->J1 and J4->J2, combined 100 signals
    seams = []
    modules = [("B05A_POOL1", "B05"), ("B06A_CONV2", "B06"), ("B07A_POOL2", "B07"),
               ("B08A_FC1", "B08"), ("B09A_FC2", "B09"), ("B10A_ARGMAX", "B10"),
               ("B11A_BUSFAB", "B11A"), ("B12A_HOSTIO", "B12A")]
    # B12A-3 -> B13A is a 30p seam with no signals (power only), handle separately
    for group, module in modules:
        names = list(PROJECTS[group]["boards"].keys())
        for i in range(len(names) - 1):
            up, dn = names[i], names[i + 1]
            if up not in pcb or dn not in pcb:
                seams.append({"module": module, "upper": up, "lower": dn, "error": "no PCB data"})
                continue
            upc, dnc = pcb[up], pcb[dn]
            pairs = []
            combined = []
            for u, l in (("J3", "J1"), ("J4", "J2")):
                a = {str(p["n"]): (p["net"] or "") for p in upc[u]["pads"]} if u in upc else {}
                b = {str(p["n"]): (p["net"] or "") for p in dnc[l]["pads"]} if l in dnc else {}
                bad = [(k, a.get(k), b.get(k)) for k in sorted(set(a) & set(b), key=lambda x: int(x))
                       if a.get(k) != b.get(k)]
                pairs.append({"pair": u + "->" + l, "upper_pins": len(a), "lower_pins": len(b),
                              "common": len(set(a) & set(b)), "diff": len(bad), "bad": bad[:10]})
                for k in sorted(set(a) & set(b), key=lambda x: int(x)):
                    net = a[k]
                    if role(net) == "signal":
                        combined.append(net)
            dup = sorted(n for n, cnt in Counter(combined).items() if cnt > 1)
            sig_unique = len(set(combined))
            seams.append({"module": module, "upper": up, "lower": dn, "pairs": pairs,
                          "signals_total": len(combined), "signals_unique": sig_unique,
                          "duplicate_signal_nets": dup,
                          "pass": all(p["diff"] == 0 and p["common"] == 60 for p in pairs)})

    # B12A-3 -> B13A
    if "B12A-3_HOSTIO" in pcb and "B13A-1_LUT" in sch:
        upc = pcb["B12A-3_HOSTIO"]
        # B13A PCB not in pads json; schematic only
        seams.append({"module": "B13A", "upper": "B12A-3_HOSTIO", "lower": "B13A-1_LUT",
                      "note": "B13A PCB pad data not in B04-B10 export; schematic only",
                      "B13A_sch_roles": {r: conn_roles(sch["B13A-1_LUT"].get(r, {})) for r in ("J1", "J2") if r in sch["B13A-1_LUT"]}})

    with open(os.path.join(ROOT, "connector_audit.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"sch_vs_pcb": mismatches, "connector_roles": roles, "seams": seams}, f,
                  ensure_ascii=False, indent=1)
    print("sch-vs-pcb issues:", len(mismatches))
    for m in mismatches[:10]:
        print(" ", m)
    print("\n60p role anomalies:")
    for r in roles:
        rr = r["roles"]
        if not (rr.get("power", 0) == 10 and rr.get("signal", 0) == 50 and rr.get("empty", 0) == 0):
            print(" ", r)
    print("\nseams:", len(seams), "FAIL:", sum(1 for s in seams if s.get("pass") is False or s.get("error")))
    for s in seams:
        if s.get("pairs"):
            print("%-5s %-18s -> %-18s pass=%s sig=%d uniq=%d dup=%s pairs=%s" % (
                s["module"], s["upper"], s["lower"], s["pass"], s["signals_total"], s["signals_unique"],
                s["duplicate_signal_nets"], [(p["pair"], p["common"], p["diff"]) for p in s["pairs"]]))
        else:
            print(" ", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
