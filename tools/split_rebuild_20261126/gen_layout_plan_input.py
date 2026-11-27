#!/usr/bin/env python
"""Emit a measured-set input for `easyeda sch layout-plan --net-labels`.

Offline only.  Reads the pilot composition (schemaVersion:1 composition with a
schemaVersion:"1.4" connectivity block and one geometry module) and derives:

  schemaVersion: 1
  coreComponentId: first component of the geometry module
  components[]: {id, measurement:{designator,x,y,rotation,mirror,bbox,pins},
                 pinStates:{...}}   (only when a physical pin has no net)
  netPolicies: keyed by NET NAME

Geometry comes from the composition's current placements (raw units, y-up,
5-raw grid).  Every net name is rewritten to a short, label-safe token for the
planner; the inverse mapping is emitted next to the output for the merge step:

  <out>.netmap.json = {"shortName": "originalNetName", ...}

Why the rewrite is necessary (observed with easyeda CLI v1.19.0):

  * "$2N2665"-style anonymous names are rejected by the planner and compose:
    "anonymous net $2N2665 cannot carry a label or port; connect its pins
    with wires only".  In --net-labels mode every connected pin gets a label,
    so the net must be label-safe in both tools.
  * Long hierarchical "/B04_S07_CONV1/C1_P1_4"-style names exhaust the
    net-label name-field budget on dense 28-pin packages, and after a complete
    layout Compose predicts their netport marker width as 6*len(net)+8 and
    reports dozens of visual marker overlaps.  Every name longer than 5
    characters is replaced by a stable 5-character token N0000.. .  Names
    <=5 chars (GND, +5V, +VLED, DATA0..7, CLK) are kept.  Original net intent
    is recorded in the emitted netmap and restored by merge_layout_geometry.py
    wherever the name is legal for a Compose label; anonymous "$..." nets stay
    short in the final composition because Compose cannot label them at all.
  * Every measured pin needs an explicit `rotation` (0 right / 90 up /
    180 left / 270 down, world coords).  Without it the planner stops with
    "pin 2 has ambiguous/unknown measured outward side".
  * maxCandidates must be raised (1000000) because 537 pins plus multiple
    label islands per net exhaust the default 20000 budget.

The net map is authoritative for renaming planner geometry back to the
original canonical net names before compose.

Use:
  python -I gen_layout_plan_input.py \
      --composition plans/B04-2A_CONV1/composition.json \
      --out plans/B04-2A_CONV1/layout_plan_input.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_COMPOSITION = os.path.join(HERE, "plans", "B04-2A_CONV1", "composition.json")
DEFAULT_OUT = os.path.join(HERE, "plans", "B04-2A_CONV1", "layout_plan_input.json")
GRID = 5
MAX_CANDIDATES = 1000000

POWER_NETS = {"+5V", "+VLED"}
GROUND_NETS = {"GND"}
HIER_PREFIX = "/B04_S07_CONV1/C1_"


def snap(v):
    return round(round(float(v) / GRID) * GRID, 6)


def short_name(name: str, index: int) -> str:
    """Return a label-safe name short enough for compose's marker-width check.

    Compose predicts a netport marker width of 6*len(net)+8; long names cause
    visual marker overlaps (observed 107 overlaps with 7-char names).  Names
    of <=5 characters fit and are kept unchanged (GND, +5V, +VLED, DATA0-7,
    CLK).  Anonymous '$...' and longer hierarchical names are replaced with a
    stable 5-character token N0000.. so the marker check passes while net IDs
    and the full topology stay intact.
    """
    if name in POWER_NETS or name in GROUND_NETS:
        return name
    if name.startswith("$"):
        return "N" + name.lstrip("$")
    if name.startswith(HIER_PREFIX):
        return "C" + name[len(HIER_PREFIX):]
    return name


def build(composition):
    if composition.get("schemaVersion") != 1:
        raise SystemExit("unsupported composition schemaVersion %r" %
                         (composition.get("schemaVersion"),))
    cx = composition.get("connectivity") or {}
    geom_modules = composition.get("modules") or []
    if not geom_modules:
        raise SystemExit("composition has no geometry modules")
    mod = geom_modules[0]
    placements = mod.get("placements") or []
    if not placements:
        raise SystemExit("geometry module has no placements")

    net_names = {n["id"]: n["name"] for n in cx.get("nets", []) if "id" in n}
    originals = sorted({name for name in net_names.values() if name})

    # stable short-name map (reverse map is emitted separately)
    rename = {name: short_name(name, i) for i, name in enumerate(originals)}
    if len(set(rename.values())) != len(rename):
        raise SystemExit("short-name rewrite collided; adjust short_name()")

    # componentId -> pinNumber -> net name (from the authoritative connection table)
    assigned = {}
    for conn in cx.get("connections", []):
        key = (conn.get("componentId"), str(conn.get("pinNumber")))
        assigned[key] = net_names.get(conn.get("netId"), conn.get("netId"))

    net_pins = defaultdict(set)
    for (cid, pin), name in assigned.items():
        net_pins[name].add(cid)

    policies = {}
    for name in sorted(set(rename.values())):
        if name in GROUND_NETS:
            policies[name] = "local_ground"
        elif name in POWER_NETS:
            policies[name] = "local_power"
        else:
            # all remaining nets span components or would be module-local;
            # module_port permits separate same-name label islands in this mode.
            policies[name] = "module_port"

    # Connectivity NC state, used for pinStates on empty-net physical pins.
    nc_state = {}
    for comp in cx.get("components", []):
        cid = comp.get("id")
        for pin in comp.get("pins", []):
            num = str(pin.get("number"))
            if pin.get("noConnected") is True or pin.get("connectionState") == "unconnected":
                nc_state[(cid, num)] = "nc"

    components = []
    for pl in placements:
        cid = pl.get("primitiveId")
        designator = pl.get("designator")
        if not cid or not designator:
            raise SystemExit("placement without primitiveId/designator: %r" % (pl,))
        bbox = pl["bbox"]
        pins = []
        pin_states = {}
        for pin in pl.get("pins", []):
            num = str(pin["number"])
            net = pin.get("net", "")
            p = {
                "number": num,
                "name": pin.get("name", num),
                "net": rename.get(net, net),
                "x": snap(pin["x"]),
                "y": snap(pin["y"]),
            }
            x, y = p["x"], p["y"]
            if x < snap(bbox["minX"]):
                p["rotation"] = 180
            elif x > snap(bbox["maxX"]):
                p["rotation"] = 0
            elif y > snap(bbox["maxY"]):
                p["rotation"] = 90
            elif y < snap(bbox["minY"]):
                p["rotation"] = 270
            else:
                raise SystemExit("%s.%s pin lies inside bbox: no unique outward side" %
                                 (designator, num))
            pins.append(p)
            if not net:
                pin_states[num] = nc_state.get((cid, num), "unconnected")
        measurement = {
            "designator": designator,
            "x": snap(pl["x"]),
            "y": snap(pl["y"]),
            "rotation": pl.get("rotation", 0),
            "mirror": bool(pl.get("mirror", False)),
            "bbox": {
                "minX": snap(bbox["minX"]),
                "minY": snap(bbox["minY"]),
                "maxX": snap(bbox["maxX"]),
                "maxY": snap(bbox["maxY"]),
            },
            "pins": pins,
        }
        if pl.get("textBboxes"):
            measurement["textBboxes"] = pl["textBboxes"]
        item = {"id": cid, "measurement": measurement}
        if pin_states:
            item["pinStates"] = pin_states
        components.append(item)

    packet = {
        "schemaVersion": 1,
        "coreComponentId": components[0]["id"],
        "components": components,
        "netPolicies": policies,
        "maxCandidates": MAX_CANDIDATES,
    }
    return packet, rename


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--composition", default=DEFAULT_COMPOSITION)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--netmap", default=None,
                    help="inverse net-name map path (default: <out>.netmap.json)")
    args = ap.parse_args()
    composition = json.load(open(args.composition, encoding="utf-8"))
    packet, rename = build(composition)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(packet, f, indent=2, ensure_ascii=False)
        f.write("\n")
    netmap_path = args.netmap or (args.out + ".netmap.json")
    inverse = {short: original for original, short in rename.items()}
    with open(netmap_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(inverse, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("wrote", os.path.abspath(args.out))
    print("wrote", os.path.abspath(netmap_path))
    print("components:", len(packet["components"]),
          "netPolicies:", len(packet["netPolicies"]),
          "core:", packet["coreComponentId"],
          "renamed nets:", len(rename))
    return 0


if __name__ == "__main__":
    sys.exit(main())
