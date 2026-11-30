# -*- coding: utf-8 -*-
"""Build the mechanical/electrical connection map for the strict Simulation3 export.

Sources:
- Simulation3/<B04..B10>/*.net  (strict exports)
- .work/auth/split_projects.json (board order / page ids)
- .work/auth/ext_headers.json     (64p module headers B05..B12, pin -> net)
- .work/auth/B04R_connmap.json    (64p J1 on every B04R board, pin -> net)
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = os.path.join(os.path.dirname(HERE), "tools", "split_rebuild_20261126")
AUTH = os.path.join(SPLIT, ".work", "auth")
sys.path.insert(0, HERE)
from merge_export import parse_protel2, netlist_path

GROUPS = [
    ("B04R_CONV1", "B04"),
    ("B05A_POOL1", "B05"),
    ("B06A_CONV2", "B06"),
    ("B07A_POOL2", "B07"),
    ("B08A_FC1", "B08"),
    ("B09A_FC2", "B09"),
    ("B10A_ARGMAX", "B10"),
]


def pinmap(path, ref):
    comps, nets = parse_protel2(path)
    m = {}
    for net, pins in nets.items():
        for r, p in pins:
            if r == ref:
                m[str(p)] = net
    return m


def active_refs(path):
    comps, nets = parse_protel2(path)
    out = {}
    for ref in ("J1", "J2", "J3", "J4"):
        pins = [net for net, members in nets.items() for r, p in members if r == ref]
        if not pins:
            continue
        sig = sum(1 for n in pins if not n.startswith("SPARE") and n not in ("GND", "+5V", "+VLED"))
        out[ref] = {"pins": len(pins), "signals": sig}
    return out


def main():
    meta = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    ext = {h["ref"]: h for h in json.load(open(os.path.join(AUTH, "ext_headers.json"), encoding="utf-8"))["headers"]}
    b04map = {b["board"]: b["pinmap"] for b in json.load(open(os.path.join(AUTH, "B04R_connmap.json"), encoding="utf-8"))["boards"]}

    seams, headers, boards = [], [], []
    for group, module in GROUPS:
        names = list(meta[group]["boards"].keys())
        for idx, bname in enumerate(names):
            path = netlist_path(module, bname)
            comps, nets = parse_protel2(path)
            refs = active_refs(path)
            top = "J1" if "J1" in refs and refs["J1"]["signals"] > 0 else None
            bot = "J3" if "J3" in refs and refs["J3"]["signals"] > 0 else None
            hdr = None
            if module == "B04":
                hdr = "J1"
                hdr_nets = len([v for v in b04map.get(idx + 1, {}).values() if v])
                hdr_pins = len(b04map.get(idx + 1, {}))
            else:
                for r, h in ext.items():
                    if h["group"] == group and h["board"] == idx + 1:
                        hdr = r
                        break
                hdr_nets = len(set(ext[hdr]["pins"].values())) if hdr else 0
                hdr_pins = len(ext[hdr]["pins"]) if hdr else 0

            rows = {
                "module": module, "group": group, "board": bname, "index": idx + 1,
                "parts": len(comps), "nets": len(nets),
                "stack_top": top or "", "stack_bottom": bot or "",
                "bus_header": hdr or "", "bus_pins": hdr_pins, "bus_nets": hdr_nets,
            }
            boards.append(rows)

            if idx + 1 < len(names) and bot:
                lower = names[idx + 1]
                lower_path = netlist_path(module, lower)
                a = pinmap(path, bot)
                b = pinmap(lower_path, "J1")
                common = set(a) & set(b)
                diff = [p for p in common if a[p] != b[p]]
                seams.append({
                    "module": module, "upper_board": bname, "upper_conn": bot,
                    "lower_board": lower, "lower_conn": "J1",
                    "common_pins": len(common), "diff_pins": len(diff),
                    "identical": "YES" if len(common) == 60 and not diff else "NO",
                })

    # B04R headers: one J1 on every board, pin-to-net map differs per board.
    for b in boards:
        if b["module"] == "B04":
            pm = b04map[b["index"]]
            b["bus_pins"] = len(pm)
            b["bus_nets"] = len(set(v for v in pm.values() if v))

    os.makedirs(os.path.join(HERE, "connectivity"), exist_ok=True)
    header_rows = [{k: b[k] for k in ["module", "group", "board", "bus_header", "bus_pins", "bus_nets"]}
                   for b in boards if b["bus_header"]]
    pin_rows = []
    for b in boards:
        if not b["bus_header"]:
            continue
        if b["module"] == "B04":
            pm = b04map[b["index"]]
            for pin in range(1, 65):
                net = pm.get(str(pin), "")
                kind = "empty" if not net else ("power" if net in ("GND", "+5V", "+VLED") else "signal")
                pin_rows.append({"module": b["module"], "board": b["board"], "header": b["bus_header"],
                                 "pin": pin, "net": net, "kind": kind})
        else:
            h = ext[b["bus_header"]]
            for pin in range(1, 65):
                net = h["pins"].get(str(pin), "")
                kind = "empty" if not net else ("power" if net in ("GND", "+5V", "+VLED") else "signal")
                pin_rows.append({"module": b["module"], "board": b["board"], "header": b["bus_header"],
                                 "pin": pin, "net": net, "kind": kind})
    for name, rows, fields in [
        ("BOARDS.csv", boards, list(boards[0].keys())),
        ("SEAMS.csv", seams, list(seams[0].keys())),
        ("HEADERS.csv", header_rows,
         ["module", "group", "board", "bus_header", "bus_pins", "bus_nets"]),
        ("HEADER_PINOUT.csv", pin_rows,
         ["module", "board", "header", "pin", "net", "kind"]),
    ]:
        with open(os.path.join(HERE, "connectivity", name), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    print("boards", len(boards), "seams", len(seams),
          "seams identical", sum(1 for s in seams if s["identical"] == "YES"))
    for s in seams:
        if s["identical"] != "YES":
            print("SEAM FAIL", s)
    print("headers", sum(1 for b in boards if b["bus_header"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
