# -*- coding: utf-8 -*-
"""Build fresh 73-board merged model (B06R assumed-good) from 2026-12-04 exports."""
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(ROOT))
SPLIT = os.path.join(PROJECT, "tools", "split_rebuild_20261126")
AUTH = os.path.join(SPLIT, ".work", "auth")
sys.path.insert(0, ROOT)
from analyze_system import parse_protel2, boards_for, PROJECTS

POWER = {"GND", "+5V", "+VLED", "LEDPWR_A"}
LOCAL_PREFIX = ("$", "AUTO_", "SPARE", "UNCONNECTED")


def qref(board, ref):
    b = re.sub(r"[^A-Za-z0-9_]", "_", board)
    return b + "__" + ref


def netkey(board, name):
    if name in POWER:
        return "G::" + name
    if name.startswith(LOCAL_PREFIX):
        return board + "::" + name
    return "G::" + name


def add_pin(model, board, module, ref, pin, name):
    qr = qref(board, ref)
    key = netkey(board, name)
    pkey = "%s|%s.%s" % (board, qr, pin)
    if pkey in model["pins"] and model["pins"][pkey] != key:
        raise RuntimeError("pin on two nets %s: %s vs %s" % (pkey, model["pins"][pkey], key))
    model["pins"][pkey] = key
    model["nets"].setdefault(key, set()).add(pkey)


def add_comp(model, board, module, ref, parttype, footprint, orig_ref=None):
    qr = qref(board, ref)
    if qr in model["comps"]:
        raise RuntimeError("duplicate comp " + qr)
    model["comps"][qr] = {"parttype": parttype, "footprint": footprint, "board": board,
                          "module": module, "ref": qr, "orig_ref": orig_ref or ref}
    return qr


def read_actual(model, board, module, path):
    comps, nets = parse_protel2(path)
    for ref, c in comps.items():
        add_comp(model, board, module, ref, c["parttype"], c["footprint"])
    for name, pins in nets.items():
        for ref, pin in pins:
            add_pin(model, board, module, ref, str(pin), name)
    return len(comps), len(nets)


def b06r_maps():
    out = {}
    for b in range(1, 6):
        p = os.path.join(AUTH, "B06A_CONV2_connmap_b%d.json" % b)
        out[b] = json.load(open(p, encoding="utf-8"))
    for b in range(6, 11):
        p = os.path.join(PROJECT, "work", "B06", "B06R_connmap_b%d.json" % b)
        out[b] = json.load(open(p, encoding="utf-8"))
    return out


def b06_parttype_lookup():
    hist = json.load(open(os.path.join(PROJECT, "Simulation3", "b06_parttypes.json"), encoding="utf-8"))
    # add XOR parts from fresh netlists
    extra = {}
    for p in [os.path.join(ROOT, "nets", "B06", "B06A-2_CONV2.net"),
              os.path.join(ROOT, "nets", "B06", "B06A-4_CONV2.net")]:
        comps, _ = parse_protel2(p)
        for r in ("U8186", "U8187"):
            if r in comps:
                extra[r] = comps[r]["parttype"]
    return hist, extra


def add_b06r_board(model, b, maps, hist, extra):
    board = "B06R-%d" % b["board"]
    module = "B06"
    nconn = 0
    # devices
    for side in ("front", "back"):
        for x in b[side]:
            src = x["board"]
            ref = x["ref"]
            pt = hist.get(src + "|" + ref)
            if pt is None and ref.endswith("_B5"):
                pt = hist.get("B06-5_CONV2|" + ref[:-3])
            if pt is None and ref in extra:
                pt = extra[ref]
            if pt is None:
                if ref.startswith("R"):
                    pt = "R0402"
                elif ref.startswith("Q"):
                    pt = "SOT-23"
                elif ref.startswith("LED") or ref.startswith("D"):
                    pt = "LED"
                elif ref.startswith("C"):
                    pt = "C0402"
                elif ref.startswith("U"):
                    raise RuntimeError("missing IC parttype %s|%s" % (src, ref))
                else:
                    pt = x.get("kind", "")
            add_comp(model, board, module, ref, pt, x.get("fp", ""), ref)
    # build nets
    for name, pins in b["nets"].items():
        for ref, pin in pins:
            add_pin(model, board, module, ref, str(pin), name)
    # ext 64p connector component
    for e in b.get("ext_conns", []):
        add_comp(model, board, module, e["ref"], "CONN-64P", e["fp"], e["ref"])
        nconn += 1
    # stack connectors: first board has only its bottom pair, last only its top pair
    m = maps[b["board"]]
    if b["board"] == 1:
        sides = ("dn",)
    elif b["board"] == 10:
        sides = ("up",)
    else:
        sides = ("up", "dn")
    for side in sides:
        for cref, pins in m.get(side, {}).items():
            add_comp(model, board, module, cref, "CONN-60P", "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4", cref)
            nconn += 1
            for pin, name in pins.items():
                add_pin(model, board, module, cref, str(pin), name)
    return nconn


def add_connector_edges(model, edges):
    """Union nets joined by physical pad pairs; record every pin pair."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for e in edges:
        union(e["net_upper_key"], e["net_lower_key"])

    # rebuild nets by component
    groups = defaultdict(set)
    for key, pins in model["nets"].items():
        groups[find(key)].update(pins)
    # choose canonical key: power names if present else first
    out = {}
    for root, pins in groups.items():
        keys = [k for k in model["nets"] if find(k) == root]
        canon = sorted(keys, key=lambda k: (0 if k in ("G::GND", "G::+5V", "G::+VLED") else 1, k))[0]
        out[canon] = pins
        # remap pins
        for p in pins:
            model["pins"][p] = canon
    model["nets"] = out


def main():
    model = {"meta": {}, "comps": {}, "pins": {}, "nets": {}}
    b06_mode = os.environ.get("B06_MODE", "assumed")
    maps = b06r_maps()
    hist, extra = b06_parttype_lookup()

    counts = []
    # actual boards; in assumed mode B06 is replaced by B06R below
    for group, module, board, path in boards_for():
        if module in ("B11_OLD", "B12_OLD", "B13_OLD"):
            continue
        if module == "B06" and b06_mode != "actual":
            continue
        c, n = read_actual(model, board, module, path)
        counts.append((board, c, n))
    if b06_mode == "assumed":
        build = json.load(open(os.path.join(PROJECT, "work", "B06", "B06R_build.json"), encoding="utf-8"))
        for b in build["boards"]:
            nc = add_b06r_board(model, b, maps, hist, extra)
            counts.append(("B06R-%d" % b["board"], b["n_devs"] + nc, len(b["nets"])))

    # physical 30p edges: all modules with PCB data + B11/B12 schematic maps + B13
    edges = []
    seam_rows = []
    # use actual PCB pad maps for B05-B10
    pcb = {r["board"]: r for r in json.load(open(os.path.join(ROOT, "connector_pads_fresh.json"), encoding="utf-8"))}
    pcb_modules = [("B05A_POOL1", "B05"), ("B07A_POOL2", "B07"),
                   ("B08A_FC1", "B08"), ("B09A_FC2", "B09"), ("B10A_ARGMAX", "B10")]
    if b06_mode == "actual":
        pcb_modules.insert(1, ("B06A_CONV2", "B06"))
    for group, module in pcb_modules:
        names = list(PROJECTS[group]["boards"].keys())
        for i in range(len(names) - 1):
            up, dn = names[i], names[i + 1]
            upc = {c["designator"]: c for c in pcb[up]["connectors"]}
            dnc = {c["designator"]: c for c in pcb[dn]["connectors"]}
            row = {"module": module, "upper": up, "lower": dn, "pairs": []}
            for u, l in (("J3", "J1"), ("J4", "J2")):
                if u not in upc or l not in dnc:
                    raise RuntimeError("missing connector %s %s %s" % (module, up, dn))
                a = {str(p["n"]): (p["net"] or "") for p in upc[u]["pads"]}
                b = {str(p["n"]): (p["net"] or "") for p in dnc[l]["pads"]}
                bad = 0
                for pin in sorted(set(a) & set(b), key=lambda x: int(x)):
                    if not a[pin] or not b[pin]:
                        continue
                    if a[pin] != b[pin]:
                        bad += 1
                        continue
                    edges.append({"kind": "30p", "module": module, "upper": up, "lower": dn,
                                  "upper_conn": u, "lower_conn": l, "pin": pin,
                                  "net": a[pin],
                                  "net_upper_key": netkey(up, a[pin]),
                                  "net_lower_key": netkey(dn, b[pin])})
                row["pairs"].append({"pair": u + "->" + l, "pins": len(set(a) & set(b)), "bad": bad})
            seam_rows.append(row)
    # B06R assumed target: seams from its own pin maps (no EDA PCB board exists)
    if b06_mode == "assumed":
        for i in range(1, 10):
            up = "B06R-%d" % i
            dn = "B06R-%d" % (i + 1)
            row = {"module": "B06", "upper": up, "lower": dn, "pairs": []}
            for u, l in (("J3", "J1"), ("J4", "J2")):
                a, b = maps[i]["dn"].get(u, {}), maps[i + 1]["up"].get(l, {})
                bad = 0
                for pin in sorted(set(a) & set(b), key=lambda x: int(x)):
                    if not a[pin] or not b[pin]:
                        continue
                    if a[pin] != b[pin]:
                        bad += 1
                        continue
                    edges.append({"kind": "30p", "module": "B06", "upper": up, "lower": dn,
                                  "upper_conn": u, "lower_conn": l, "pin": pin,
                                  "net": a[pin],
                                  "net_upper_key": netkey(up, a[pin]),
                                  "net_lower_key": netkey(dn, b[pin])})
                row["pairs"].append({"pair": u + "->" + l, "pins": len(set(a) & set(b)), "bad": bad})
            seam_rows.append(row)
    # B11/B12 schematic maps (no PCB export)
    for group, module in [("B11A_BUSFAB", "B11A"), ("B12A_HOSTIO", "B12A")]:
        names = list(PROJECTS[group]["boards"].keys())
        for i in range(len(names) - 1):
            up, dn = names[i], names[i + 1]
            p_up = os.path.join(ROOT, "nets", module, up + ".net")
            p_dn = os.path.join(ROOT, "nets", module, dn + ".net")
            _, _, pm_up = load_sch(p_up)
            _, _, pm_dn = load_sch(p_dn)
            row = {"module": module, "upper": up, "lower": dn, "pairs": []}
            for u, l in (("J3", "J1"), ("J4", "J2")):
                a, b = pm_up.get(u, {}), pm_dn.get(l, {})
                bad = 0
                for pin in sorted(set(a) & set(b), key=lambda x: int(x)):
                    if not a[pin] or not b[pin]:
                        continue
                    if a[pin] != b[pin]:
                        bad += 1
                        continue
                    edges.append({"kind": "30p", "module": module, "upper": up, "lower": dn,
                                  "upper_conn": u, "lower_conn": l, "pin": pin,
                                  "net": a[pin],
                                  "net_upper_key": netkey(up, a[pin]),
                                  "net_lower_key": netkey(dn, b[pin])})
                row["pairs"].append({"pair": u + "->" + l, "pins": len(set(a) & set(b)), "bad": bad})
            seam_rows.append(row)
    # B12A-3 -> B13A-1 (schematic)
    up, dn = "B12A-3_HOSTIO", "B13A-1_LUT"
    _, _, pm_up = load_sch(os.path.join(ROOT, "nets", "B12A", up + ".net"))
    _, _, pm_dn = load_sch(os.path.join(ROOT, "nets", "B13A", dn + ".net"))
    row = {"module": "B13A", "upper": up, "lower": dn, "pairs": []}
    for u, l in (("J3", "J1"), ("J4", "J2")):
        a, b = pm_up.get(u, {}), pm_dn.get(l, {})
        bad = 0
        for pin in sorted(set(a) & set(b), key=lambda x: int(x)):
            if not a[pin] or not b[pin]:
                continue
            if a[pin] != b[pin]:
                bad += 1
                continue
            edges.append({"kind": "30p", "module": "B13A", "upper": up, "lower": dn,
                          "upper_conn": u, "lower_conn": l, "pin": pin,
                          "net": a[pin],
                          "net_upper_key": netkey(up, a[pin]),
                          "net_lower_key": netkey(dn, b[pin])})
        row["pairs"].append({"pair": u + "->" + l, "pins": len(set(a) & set(b)), "bad": bad})
    seam_rows.append(row)

    # apply physical unions
    add_connector_edges(model, edges)

    model["meta"] = {
        "source": "fresh 2026-12-04 EDA export",
        "boards": len(counts),
        "b06_mode": "B06R assumed-good (actual B06A incomplete; B06-5 redistributed by B06R offline target)",
        "net_merge": "global names merged; $/AUTO_/SPARE/UNCONNECTED board-local; 30p seams joined by physical pad pairs",
        "power_global": sorted(POWER),
        "counts": counts,
    }
    with open(os.path.join(ROOT, "merged_system_fresh.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": model["meta"], "comps": model["comps"],
                   "pins": model["pins"], "nets": {k: sorted(v) for k, v in model["nets"].items()}},
                  f, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "connector_edges_fresh.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"edges": edges, "seams": seam_rows}, f, ensure_ascii=False, indent=1)
    print("boards", len(counts), "comps", len(model["comps"]), "nets", len(model["nets"]),
          "pins", len(model["pins"]), "edges", len(edges))
    print("counts", counts)
    print("seams", len(seam_rows), "bad pairs", sum(1 for s in seam_rows for p in s["pairs"] if p["bad"]))
    return 0


def load_sch(path):
    comps, nets = parse_protel2(path)
    pinmap = {}
    for net, members in nets.items():
        for ref, pin in members:
            pinmap.setdefault(ref, {})[str(pin)] = net
    return comps, nets, pinmap


if __name__ == "__main__":
    sys.exit(main())
