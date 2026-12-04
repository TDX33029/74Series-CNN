# -*- coding: utf-8 -*-
"""Inventory and seam audit from the fresh 2026-12-04 exports."""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(ROOT))
SPLIT = os.path.join(PROJECT, "tools", "split_rebuild_20261126")
PROJECTS = json.load(open(os.path.join(SPLIT, ".work", "auth", "split_projects.json"), encoding="utf-8"))


def parse_protel2(path):
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps, nets = {}, {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            rec = {}
            j = i + 1
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT", "COMMENT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = {"parttype": rec.get("PARTTYPE", ""),
                              "footprint": rec.get("FOOTPRINT", ""),
                              "comment": rec.get("COMMENT", "")}
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            pins = set()
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pins.add((rp[:k], rp[k + 1:]))
                j += 1
            if name:
                nets.setdefault(name, set()).update(pins)
            i = j + 1
        else:
            i += 1
    return comps, nets


def load(path):
    comps, nets = parse_protel2(path)
    pinmap = {}
    for net, members in nets.items():
        for ref, pin in members:
            pinmap.setdefault(ref, {})[str(pin)] = net
    return comps, nets, pinmap


def conn_inventory(pinmap):
    out = {}
    for ref, pins in pinmap.items():
        if not ref.startswith("J"):
            continue
        if len(pins) < 30:
            continue
        sig = sorted(n for n in pins.values() if n and not n.startswith(("SPARE", "$", "AUTO_")) and n not in ("GND", "+5V", "+VLED"))
        out[ref] = {"pins": len(pins), "signals": len(sig),
                    "power": sum(1 for n in pins.values() if n in ("GND", "+5V", "+VLED")),
                    "empty": sum(1 for n in pins.values() if not n)}
    return out


def boards_for():
    out = []
    for f in ["B01_SUPERVISOR", "B02_TIMING"] + ["B03-%d_MEMORY" % i for i in range(1, 9)]:
        out.append(("ORIG", "B01-B03", f, os.path.join(ROOT, "nets", "original", f + ".net")))
    for f in ["B11-1_BUSFAB", "B11-2_BUSFAB"]:
        out.append(("B11_OLD", "B11_OLD", f, os.path.join(ROOT, "nets", "original", f + ".net")))
    for f in ["B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO"]:
        out.append(("B12_OLD", "B12_OLD", f, os.path.join(ROOT, "nets", "original", f + ".net")))
    out.append(("B13_OLD", "B13_OLD", "B13_LUT_REF", os.path.join(ROOT, "nets", "original", "B13_LUT_REF.net")))
    for group, module in [("B04R_CONV1", "B04R"), ("B05A_POOL1", "B05"), ("B06A_CONV2", "B06"),
                          ("B07A_POOL2", "B07"), ("B08A_FC1", "B08"), ("B09A_FC2", "B09"),
                          ("B10A_ARGMAX", "B10"), ("B11A_BUSFAB", "B11A"), ("B12A_HOSTIO", "B12A"),
                          ("B13A_LUT", "B13A")]:
        for f in PROJECTS[group]["boards"]:
            out.append((group, module, f, os.path.join(ROOT, "nets", module, f + ".net")))
    return out


def main():
    pcb = {r["board"]: r for r in json.load(open(os.path.join(ROOT, "connector_pads_fresh.json"), encoding="utf-8"))}
    rows = []
    for group, module, board, path in boards_for():
        if not os.path.exists(path):
            raise RuntimeError("missing " + path)
        comps, nets, pinmap = load(path)
        inv = conn_inventory(pinmap)
        pcbrow = pcb.get(board)
        pcb_inv = {}
        if pcbrow:
            for c in pcbrow["connectors"]:
                pins = {str(p["n"]): (p["net"] or "") for p in c["pads"]}
                sig = [n for n in pins.values() if n and not n.startswith(("SPARE", "$", "AUTO_")) and n not in ("GND", "+5V", "+VLED")]
                pcb_inv[c["designator"]] = {"pins": len(pins), "signals": len(sig),
                                            "power": sum(1 for n in pins.values() if n in ("GND", "+5V", "+VLED")),
                                            "footprint": c.get("footprint", {}).get("name", ""),
                                            "layer": c.get("layer") if "layer" in c else c.get("layer")}
        rows.append({"group": group, "module": module, "board": board,
                     "parts": len(comps), "nets": len(nets),
                     "connectors_sch": inv, "connectors_pcb": pcb_inv,
                     "pcb_totalComponents": pcbrow["totalComponents"] if pcbrow else None})
    # exact schematic vs pcb pin map comparison for matching J refs
    mismatches = []
    for r in rows:
        if not r["connectors_pcb"]:
            continue
        _, _, pinmap = load(next(p for g, m, b, p in boards_for() if b == r["board"]))
        pcbrow = pcb[r["board"]]
        for c in pcbrow["connectors"]:
            ref = c["designator"]
            pm_pcb = {str(p["n"]): (p["net"] or "") for p in c["pads"]}
            pm_sch = pinmap.get(ref, {})
            if len(pm_sch) != len(pm_pcb):
                mismatches.append({"board": r["board"], "ref": ref,
                                   "issue": "pin count %d vs %d" % (len(pm_sch), len(pm_pcb))})
                continue
            diffs = [(k, pm_sch.get(k), pm_pcb.get(k)) for k in pm_pcb if pm_sch.get(k) != pm_pcb.get(k)]
            if diffs:
                mismatches.append({"board": r["board"], "ref": ref, "issue": "net mismatch", "diffs": diffs[:10]})
    # seam audit on PCB actual pads: J3/J4 upper -> J1/J2 lower
    seams = []
    for group, module in [("B05A_POOL1", "B05"), ("B06A_CONV2", "B06"), ("B07A_POOL2", "B07"),
                          ("B08A_FC1", "B08"), ("B09A_FC2", "B09"), ("B10A_ARGMAX", "B10")]:
        names = list(PROJECTS[group]["boards"].keys())
        for i in range(len(names) - 1):
            up, dn = names[i], names[i + 1]
            if up not in pcb or dn not in pcb:
                seams.append({"module": module, "upper": up, "lower": dn, "error": "missing PCB row"})
                continue
            upc = {c["designator"]: c for c in pcb[up]["connectors"]}
            dnc = {c["designator"]: c for c in pcb[dn]["connectors"]}
            for u, l in (("J3", "J1"), ("J4", "J2")):
                if u not in upc or l not in dnc:
                    seams.append({"module": module, "upper": up, "lower": dn, "pair": u + "->" + l,
                                  "error": "missing connector", "upper_conns": sorted(upc), "lower_conns": sorted(dnc)})
                    continue
                a = {str(p["n"]): (p["net"] or "") for p in upc[u]["pads"]}
                b = {str(p["n"]): (p["net"] or "") for p in dnc[l]["pads"]}
                common = set(a) & set(b)
                diffs = [(k, a[k], b[k]) for k in sorted(common, key=lambda x: int(x))]
                bad = [d for d in diffs if d[1] != d[2]]
                seams.append({"module": module, "upper": up, "lower": dn, "pair": u + "->" + l,
                              "upper_pins": len(a), "lower_pins": len(b), "common": len(common),
                              "identical_pins": len(common) - len(bad), "diff_pins": len(bad),
                              "diffs": bad[:20]})
    with open(os.path.join(ROOT, "inventory.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"boards": rows, "sch_vs_pcb_mismatches": mismatches, "seams": seams}, f, ensure_ascii=False, indent=1)
    print("boards", len(rows))
    for r in rows:
        print("%-10s %-22s parts=%-4d nets=%-4d sch=%s pcb=%s" % (
            r["module"], r["board"], r["parts"], r["nets"],
            {k: (v["pins"], v["signals"]) for k, v in r["connectors_sch"].items()},
            {k: (v["pins"], v["signals"]) for k, v in r["connectors_pcb"].items()}))
    print("\nsch-vs-pcb mismatches:", len(mismatches))
    for m in mismatches[:20]:
        print(" ", m)
    print("\nseams:", len(seams), "FAIL:", sum(1 for s in seams if s.get("diff_pins") or s.get("error")))
    for s in seams:
        if s.get("diff_pins") or s.get("error"):
            print(" ", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
