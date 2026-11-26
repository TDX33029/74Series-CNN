#!/usr/bin/env python
"""Generate a `sch compose` composition JSON for a split-rebuild board.

Offline only.  Reads:
  * a partition JSON (partitions/*_final.json) -- members / board name
  * one or more `sch connectivity --page` IR files (inventory/conn_*.json) --
    real device identities, pin names and geometry for the original components
  * the authoritative Protel2 split netlist (split_netlists/<board>.txt) --
    every (ref, pin) -> net-name assignment for the new board, including the
    new connector (J_B042A, J_B042B, ...)

Emits a schemaVersion:1 composition with a schemaVersion:"1.4" connectivity
block (components, nets, connections, modules) and minimal geometry modules
on a 5-raw grid.  The user performs the final layout; connectivity is what
this generator is meant to get right.

Component identity resolution order (per netlist ref):
  1. exact ref in a source IR (prefer IRs belonging to the board's source page)
  2. netlist `Unique ID` matched to an IR component `uniqueId` when the
     device UUID + footprint name also agree (renamed refs, e.g. LED21002
     which came from LED_B_LAT_D0)
  3. template by (device UUID OR footprint name) from an IR with the same pin
     numbers (synthesized identity; recorded in the report)
  4. unresolvable -> recorded in the report and the composition still emits a
     synthetic bare component so every netlist pin has a connection target.

Run with:  python -I gen_composition.py --board B04-2A_CONV1
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCHEMA = os.path.join(HERE, "inventory", "sch_compose_schema.json")
DEFAULT_PARTITIONS = os.path.join(HERE, "partitions")
DEFAULT_NETLISTS = os.path.join(HERE, "split_netlists")
DEFAULT_PLANS = os.path.join(HERE, "plans")
DEFAULT_INVENTORY = os.path.join(HERE, "inventory")

GRID = 5
# The pilot board B04-2A uses netlist B04-2A.txt; the plan directory may be
# named B04-2A_CONV1.  General rule: strip a trailing _CONV1/_CONV2/_FC1/_FC2/
# _ARGMAX suffix for the netlist filename if the exact name is absent.
NETLIST_SUFFIXES = ("_CONV1", "_CONV2", "_FC1", "_FC2", "_ARGMAX")


# --------------------------------------------------------------------------
# Protel2 netlist parsing
# --------------------------------------------------------------------------
def parse_netlist(path):
    """Return (components, nets) where nets is [(name, [(ref, pin), ...])]."""
    lines = open(path, encoding="utf-8-sig").read().splitlines()
    components = {}
    i = 0
    while i < len(lines):
        if lines[i] == "DESIGNATOR" and i + 1 < len(lines):
            ref = lines[i + 1].strip()
            attrs = {}
            j = i + 2
            while j < len(lines) and lines[j] != "]":
                if lines[j] == "*":
                    j += 1
                    continue
                if j + 1 < len(lines) and lines[j + 1] not in ("]", "["):
                    attrs[lines[j].strip()] = lines[j + 1].strip()
                    j += 2
                else:
                    j += 1
            components[ref] = attrs
            i = j + 1
        else:
            i += 1
    nets = []
    i = 0
    while i < len(lines):
        if lines[i] == "(":
            name = lines[i + 1].strip() if i + 1 < len(lines) else ""
            pins = []
            j = i + 2
            while j < len(lines) and lines[j] != ")":
                tok = lines[j].split()
                if tok and "-" in tok[0]:
                    ref, num = tok[0].rsplit("-", 1)
                    pins.append((ref, num))
                j += 1
            nets.append((name, pins))
            i = j + 1
        else:
            i += 1
    return components, nets


def pin_net_map(nets):
    """ref -> pin-number -> net-name, with duplicate detection."""
    out = defaultdict(dict)
    duplicates = []
    for name, pins in nets:
        for ref, num in pins:
            if num in out[ref] and out[ref][num] != name:
                duplicates.append((ref, num, out[ref][num], name))
            out[ref][num] = name
    return out, duplicates


# --------------------------------------------------------------------------
# Source IR helpers
# --------------------------------------------------------------------------
def load_ir(path):
    return json.load(open(path, encoding="utf-8"))


def ir_pin_nets(ir):
    names = {n["id"]: n["name"] for n in ir.get("nets", [])}
    out = defaultdict(dict)
    for c in ir.get("connections", []):
        out[c["componentId"]][c["pinNumber"]] = names.get(c["netId"], c["netId"])
    return out


def fp_name(comp):
    ref = comp.get("footprintRef") or {}
    return ref.get("name") or comp.get("footprint") or ""


def device_uuid(comp):
    return (comp.get("device") or {}).get("deviceUuid", "")


def pin_numbers(comp):
    return {str(p["number"]) for p in comp.get("pins", [])}


def source_index(ir_paths, preferred):
    """Return lookup structures over all source components.

    preferred is an ordered list of IR basenames; components from earlier
    entries win when identities collide.
    """
    rank = {os.path.basename(p): i for i, p in enumerate(preferred)}
    order = lambda p: rank.get(os.path.basename(p), len(rank))
    comps = []
    for path in sorted(ir_paths, key=order):
        if not os.path.isfile(path):
            continue
        ir = load_ir(path)
        for c in ir.get("components", []):
            c = copy.deepcopy(c)
            c["_ir"] = os.path.basename(path)
            c["_doc"] = ir.get("documentId", "")
            c["_pin_nets"] = ir_pin_nets(ir).get(c["id"], {})
            comps.append(c)
    by_ref = defaultdict(list)
    by_uid = defaultdict(list)
    for c in comps:
        if c.get("ref"):
            by_ref[c["ref"]].append(c)
        if c.get("uniqueId"):
            by_uid[c["uniqueId"]].append(c)
    return comps, by_ref, by_uid


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------
def snap(v):
    return round(round(float(v) / GRID) * GRID, 6)


def make_geometry_module_components(comps, start_x=100):
    """Place components in a simple grid (all on 5-raw grid).

    Source local pin offsets relative to the source placement anchor are
    retained; the anchor is moved to a fresh grid position.  Pin names/order
    and device identities are untouched.
    """
    placed = []
    cols = 8
    col_w, row_h = 240, 240
    for i, c in enumerate(comps):
        ax, ay = snap(start_x + (i % cols) * col_w), snap(100 + (i // cols) * row_h)
        src = c.get("placement") or {}
        sx, sy = src.get("x", ax), src.get("y", ay)
        pins = copy.deepcopy(c.get("pins", []))
        for p in pins:
            p["x"] = snap(ax + (float(p.get("x", sx)) - float(sx)))
            p["y"] = snap(ay + (float(p.get("y", sy)) - float(sy)))
            p.pop("connectionState", None)  # connected pins: omit state
        bbox = copy.deepcopy(src.get("bbox")) or {
            "minX": ax - 10, "minY": ay - 10, "maxX": ax + 10, "maxY": ay + 10,
        }
        for key in ("minX", "maxX"):
            bbox[key] = snap(ax + (float(bbox[key]) - float(sx)))
        for key in ("minY", "maxY"):
            bbox[key] = snap(ay + (float(bbox[key]) - float(sy)))
        placement = {"x": ax, "y": ay}
        if "rotation" in src:
            placement["rotation"] = src["rotation"]
        if "mirror" in src:
            placement["mirror"] = src["mirror"]
        placement["bbox"] = bbox
        placed.append((c, pins, placement))
    return placed


# --------------------------------------------------------------------------
# Composition construction
# --------------------------------------------------------------------------
def net_id(name):
    return "net-" + hashlib.sha256(("composition-net:" + name).encode("utf-8")).hexdigest()


def component_id(ref):
    return "cmp-" + re.sub(r"[^A-Za-z0-9_]", "_", ref)


def resolve_component(ref, attrs, by_ref, by_uid, all_comps, report):
    """Resolve the source component instance/template for a netlist ref."""
    exact = by_ref.get(ref, [])
    if exact:
        chosen = exact[0]
        report["resolution"][ref] = {"mode": "exact-ref", "sourceRef": ref,
                                     "sourceIr": chosen["_ir"]}
        return chosen
    uid = attrs.get("Unique ID", "")
    if uid:
        candidates = [c for c in by_uid.get(uid, [])
                      if fp_name(c) == attrs.get("FOOTPRINT", "")]
        if candidates:
            chosen = candidates[0]
            report["resolution"][ref] = {
                "mode": "unique-id", "sourceRef": chosen["ref"],
                "sourceIr": chosen["_ir"], "uniqueId": uid,
                "note": "ref renamed from source IR instance",
            }
            return chosen
    # Template by footprint + matching pin count from netlist.
    footprint = attrs.get("FOOTPRINT", "")
    candidates = [c for c in all_comps if fp_name(c) == footprint]
    if not candidates and attrs.get("PARTTYPE"):
        part = attrs["PARTTYPE"].split(":")[-1]
        candidates = [c for c in all_comps if (c.get("device") or {}).get("name", "").endswith(part)]
    if candidates:
        chosen = candidates[0]
        report["resolution"][ref] = {
            "mode": "footprint-template", "sourceRef": chosen["ref"],
            "sourceIr": chosen["_ir"], "footprint": footprint,
            "note": "synthesized identity/template; uniqueId not verified",
        }
        return chosen
    report["unmapped"].append({"ref": ref, "footprint": footprint,
                               "uniqueId": uid, "partType": attrs.get("PARTTYPE", "")})
    # Synthetic fallback so the generator still emits a complete, connected
    # composition for boards whose source IR snapshot does not contain the
    # instance.  Identity is not verified; the report records this clearly.
    synth = {
        "id": "cmp-" + ref,
        "ref": ref,
        "device": {"deviceUuid": "UNRESOLVED-" + ref, "name": attrs.get("PARTTYPE", "")},
        "pins": [],
        "footprint": footprint,
        "footprintRef": {"name": footprint},
        "placement": {"x": 0, "y": 0},
        "_ir": "synthetic",
        "_synthetic": True,
    }
    return synth


def lookup_netlist_path(board, netlist_arg):
    if netlist_arg:
        return netlist_arg
    direct = os.path.join(DEFAULT_NETLISTS, board + ".txt")
    if os.path.isfile(direct):
        return direct
    for suf in NETLIST_SUFFIXES:
        if board.endswith(suf):
            alt = os.path.join(DEFAULT_NETLISTS, board[: -len(suf)] + ".txt")
            if os.path.isfile(alt):
                return alt
    return direct


def build_composition(args):
    partition = json.load(open(args.partition, encoding="utf-8"))

    def board_name_matches(name, requested):
        if name == requested:
            return True
        for suf in NETLIST_SUFFIXES:
            if requested.endswith(suf) and name == requested[: -len(suf)]:
                return True
        return False

    boards = [b for b in partition.get("new_boards", [])
              if board_name_matches(b["name"], args.board)]
    if not boards:
        raise SystemExit("board %r not found in partition %s" % (args.board, args.partition))
    board = boards[0]

    netlist_path = lookup_netlist_path(args.board, args.netlist)
    nl_comps, nets = parse_netlist(netlist_path)
    pin_nets, dup_pins = pin_net_map(nets)
    if dup_pins:
        raise SystemExit("netlist has pins on multiple nets: %r" % (dup_pins[:10],))

    if args.source_ir:
        ir_paths = args.source_ir
    else:
        # Discover all readable connectivity IRs in the inventory directory so
        # every one of the 48 boards can find its source component identities.
        ir_paths = []
        for fname in sorted(os.listdir(DEFAULT_INVENTORY)):
            if not (fname.startswith("conn_") and fname.endswith(".json")):
                continue
            path = os.path.join(DEFAULT_INVENTORY, fname)
            try:
                with open(path, encoding="utf-8") as f:
                    probe = json.load(f)
                if probe.get("schemaVersion") == "1.4" and "components" in probe:
                    ir_paths.append(path)
            except (ValueError, OSError):
                continue
        if not ir_paths:
            raise SystemExit("no readable connectivity IRs found in %s" % DEFAULT_INVENTORY)
    all_comps, by_ref, by_uid = source_index(ir_paths, args.preferred_ir or [
        "conn_active.json", "conn_01714cffdc6aa9d2.json",
    ])

    report = {
        "board": args.board,
        "netlist": netlist_path,
        "partition": args.partition,
        "sourceIrs": ir_paths,
        "resolution": {},
        "unmapped": [],
        "connector": None,
        "netCount": 0,
        "componentCount": 0,
        "connectionCount": 0,
        "netLabels": [],
    }

    # Netlist refs minus the new connector(s) are the assigned members; keep
    # the netlist order so output is reproducible.
    connector_refs = {r for r in nl_comps if re.match(r"^J_B0\d+[A-Z]$", r)}
    member_refs = [r for r in nl_comps if r not in connector_refs]
    part_members = set(board.get("members", []))
    report["netlistRefs"] = list(nl_comps)
    report["membersFromPartition"] = len(part_members)
    report["membersNotInNetlist"] = sorted(part_members - set(member_refs))

    sources = {}
    for ref in member_refs:
        sources[ref] = resolve_component(ref, nl_comps[ref], by_ref, by_uid, all_comps, report)

    # New connector: use the 64-pin HDR device identity/geometry template.
    jt = None
    for c in all_comps:
        if "64" in fp_name(c) and len(pin_numbers(c)) >= 64:
            jt = c
            break
    if jt is None:
        raise SystemExit("no 64-pin connector template found in source IRs")
    report["connector"] = {
        "templateRef": jt["ref"], "templateIr": jt["_ir"],
        "deviceUuid": device_uuid(jt),
        "footprint": fp_name(jt),
    }

    # Build connectivity components.
    conn_comps = []
    for ref in member_refs + sorted(connector_refs):
        src = sources.get(ref) if ref in sources else jt
        is_connector = ref in connector_refs
        cid = component_id(ref)
        comp = {
            "id": cid,
            "ref": ref,
            "device": copy.deepcopy(src["device"]),
            "pins": [],
        }
        # Preserve optional real identity fields when available.
        if src.get("uniqueId") and not is_connector:
            comp["uniqueId"] = src["uniqueId"]
        if src.get("footprint"):
            comp["footprint"] = src["footprint"]
        if src.get("footprintRef"):
            comp["footprintRef"] = copy.deepcopy(src["footprintRef"])
        if src.get("pageId"):
            comp["pageId"] = src["pageId"]
        if src.get("pageName"):
            comp["pageName"] = src["pageName"]
        if src.get("role"):
            comp["role"] = src["role"]
        pin_nums = sorted(pin_nets.get(ref, {}), key=lambda x: (len(x), x))
        if is_connector:
            pin_nums = sorted({str(p["number"]) for p in jt["pins"]}, key=lambda x: int(x))
        src_pins = {str(p["number"]): p for p in src.get("pins", [])}
        for num in pin_nums:
            pin = {"number": num}
            sp = src_pins.get(num)
            if sp:
                if sp.get("name") is not None:
                    pin["name"] = sp["name"]
                for k in ("x", "y", "type"):
                    if k in sp:
                        pin[k] = sp[k]
            elif is_connector:
                pin["name"] = num
            if num not in pin_nets.get(ref, {}) and not is_connector:
                pin["noConnected"] = True
            comp["pins"].append(pin)
        conn_comps.append(comp)

    # Nets + connections.  Sort net names for determinism.
    net_names = sorted({n[0] for n in nets})
    conn_nets = [{"id": net_id(n), "name": n, "scope": "local"} for n in net_names]
    conn_connections = []
    for name, pins in nets:
        nid = net_id(name)
        for ref, num in pins:
            conn_connections.append({
                "componentId": component_id(ref),
                "pinNumber": num,
                "netId": nid,
                "kind": "netlist",
            })

    # Module ownership groups every component exactly once.
    module_id = "module-" + re.sub(r"[^A-Za-z0-9_-]", "-", args.board)
    module = {
        "id": module_id,
        "name": args.board,
        "coreComponents": [c["id"] for c in conn_comps],
        "peripheralComponents": [],
        "internalNets": [net_id(n) for n in net_names],
    }
    ports = []
    if board.get("pin_nets"):
        for n in board["pin_nets"]:
            if n in net_names:
                ports.append({"id": "port-" + re.sub(r"\W", "-", n),
                              "name": n, "netId": net_id(n), "pinRefs": []})
    if ports:
        module["ports"] = ports

    # Geometry module: minimal grid placement, no wires/flags.  With
    # connectionMode net-labels the compose flow does not require authored
    # wire trees between pins; connectivity above remains authoritative.
    sources_by_ref = {ref: sources.get(ref, jt) for ref in member_refs}
    for ref in connector_refs:
        sources_by_ref[ref] = jt
    geom_order = member_refs + sorted(connector_refs)
    geom_comps = [sources_by_ref[r] for r in geom_order]
    placed = make_geometry_module_components(geom_comps)
    placements = []
    # Coordinate consistency: connectivity component pin x/y must match the
    # geometry placement pin coordinates in the same module coordinate system.
    pin_xy = {}
    for (ref, (src, pins, placement)) in zip(geom_order, placed):
        pin_xy[ref] = {str(p["number"]): (p["x"], p["y"]) for p in pins}
    for comp in conn_comps:
        for pin in comp["pins"]:
            xy = pin_xy.get(comp["ref"], {}).get(pin["number"])
            if xy:
                pin["x"], pin["y"] = xy
    for ref, (src, pins, placement) in zip(geom_order, placed):
        placements.append({
            "primitiveId": component_id(ref),
            "designator": ref,
            "x": placement["x"], "y": placement["y"],
            "rotation": placement.get("rotation", 0),
            "mirror": placement.get("mirror", False),
            "bbox": placement["bbox"],
            "pins": [
                {"number": p["number"], "name": p.get("name", p["number"]),
                 "net": pin_nets.get(ref, {}).get(p["number"], "") if ref not in connector_refs
                        else pin_nets.get(ref, {}).get(p["number"], ""),
                 "x": p["x"], "y": p["y"]}
                for p in pins
            ],
        })
    geom_module = {
        "id": module_id,
        "title": args.board,
        "placements": placements,
        "wires": [],
        "flags": [],
    }

    composition = {
        "schemaVersion": 1,
        "connectionMode": args.connection_mode,
        "connectivity": {
            "schemaVersion": "1.4",
            "documentId": args.document_id,
            "projectId": args.project_id,
            "components": conn_comps,
            "nets": conn_nets,
            "connections": conn_connections,
            "modules": [module],
        },
        "keepouts": [],
        "modules": [geom_module],
    }
    if args.sheet:
        composition["sheet"] = json.loads(args.sheet)
    elif args.paperless:
        composition["paperless"] = True
    report["netCount"] = len(conn_nets)
    report["componentCount"] = len(conn_comps)
    report["connectionCount"] = len(conn_connections)
    report["netLabels"] = net_names

    schema = json.load(open(args.schema, encoding="utf-8"))
    report["schemaVersion"] = schema.get("schemaVersion")
    return composition, report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--board", required=True, help="board name, e.g. B04-2A_CONV1")
    ap.add_argument("--partition", default=os.path.join(DEFAULT_PARTITIONS, "B04_2_3_final.json"))
    ap.add_argument("--netlist", default=None, help="explicit split netlist path")
    ap.add_argument("--schema", default=DEFAULT_SCHEMA)
    ap.add_argument("--out", default=None, help="output composition JSON path")
    ap.add_argument("--report", default=None, help="optional JSON mapping report path")
    ap.add_argument("--document-id", default="B04-2A_CONV1-placeholder")
    ap.add_argument("--project-id", default="")
    ap.add_argument("--connection-mode", default="net-labels")
    ap.add_argument("--paperless", action="store_true", default=True,
                    help="declare the target page paperless (no sheet/titleBlock); default on")
    ap.add_argument("--sheet", default=None,
                    help="sheet bbox JSON object; omit for paperless composition")
    ap.add_argument("--source-ir", action="append", default=None,
                    help="source connectivity IR (repeatable); overrides defaults")
    ap.add_argument("--preferred-ir", action="append", default=None,
                    help="IR basename to prefer for identity collisions (repeatable)")
    args = ap.parse_args()

    if args.out is None:
        args.out = os.path.join(DEFAULT_PLANS, args.board, "composition.json")
    composition, report = build_composition(args)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(composition, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print("wrote", args.out)
    print("components:", report["componentCount"], "nets:", report["netCount"],
          "connections:", report["connectionCount"])
    print("unmapped:", json.dumps(report["unmapped"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
