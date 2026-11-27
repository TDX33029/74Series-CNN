#!/usr/bin/env python
"""Merge `sch layout-plan --net-labels` geometry into the pilot composition.

Offline only.  Takes:

  --composition   the pilot composition.json (connectivity must be preserved)
  --geometry      layout-plan output (placements/wires/flags)
  --netmap        short-name -> original canonical net name (from
                  gen_layout_plan_input.py)
  --out           composition_with_geometry.json

Gain: compose --from composition_with_geometry.json then validates.  Key rules
learned from the CLI (v1.19.0):

  * The planner uses short label-safe tokens for every net name longer than 5
    characters.  Compose predicts netport marker width as 6*len(net)+8, so
    restoring the original long names would reintroduce visual marker overlaps
    (observed 107 overlaps).  Therefore the final composition keeps the short
    token for all such nets, in connectivity.nets as well as in geometry.
    Net IDs stay unchanged, so connections still bind and full topology is
    intact; the emitted netmap preserves the original names for traceability.
  * Names of 5 characters or fewer (GND, +5V, +VLED, DATA0..7, CLK) are already
    label-safe and are left untouched by the generator and this merge.
  * Exact planner placement geometry is used.  `primitiveId` is restored by
    designator (the planner leaves it empty).  Connectivity pin x/y are
    synchronized with the placement pins so compose's geometry-vs-IR gate
    passes.
  * No connectivity module/pin/net/NC/ownership changes: only names of nets
    that cannot be legal labels are rewritten (with their net IDs intact).

Use:
  python -I merge_layout_geometry.py \
      --composition plans/B04-2A_CONV1/composition.json \
      --geometry plans/B04-2A_CONV1/local_geometry.json \
      --netmap plans/B04-2A_CONV1/layout_plan_input.json.netmap.json \
      --out plans/B04-2A_CONV1/composition_with_geometry.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "plans", "B04-2A_CONV1")


def remap_net(name, netmap):
    """Apply short->original map repeatedly? No: exactly one step is enough."""
    return netmap.get(name, name)


def build(composition, geometry, netmap):
    if geometry.get("layoutMode") != "net-labels":
        raise SystemExit("geometry must be from layout-plan --net-labels")
    if composition.get("schemaVersion") != 1:
        raise SystemExit("unsupported composition schemaVersion")

    out = json.loads(json.dumps(composition))  # deep copy

    # Restore original net names where they are legal labels (hierarchical
    # short-name rewrite).  Anonymous nets are kept short: compose cannot
    # accept a $-prefixed label name at all.
    # Connectivity still carries original net names.  Rename every net to the
    # planner's label-safe token (one step); net IDs stay unchanged, so all
    # connections and full topology remain intact.  Anonymous "$..." nets must
    # stay short because compose cannot label a $-prefixed net at all.
    original_to_short = {orig: short for short, orig in netmap.items()}
    for net in out["connectivity"].get("nets", []):
        if net.get("name") in original_to_short:
            net["name"] = original_to_short[net["name"]]

    # Rename net labels in geometry that are NOT anonymous back to originals.
    hier_map = {short: orig for short, orig in netmap.items()
                if not orig.startswith("$")}

    def fix_net_name(name):
        # The map keys are short planner names.  Hierarchical nets resolve to
        # a short token here too, so use the full short->original map and then
        # its inverse to apply the same rename as connectivity.nets.
        return original_to_short.get(hier_map.get(name, name), name)

    placements = []
    by_ref = {p.get("designator"): p for p in out["modules"][0].get("placements", [])}
    for pl in geometry.get("placements", []):
        ref = pl.get("designator")
        if ref not in by_ref:
            raise SystemExit("geometry placement %r not in composition" % ref)
        q = json.loads(json.dumps(pl))
        q["primitiveId"] = by_ref[ref]["primitiveId"]
        for pin in q.get("pins", []):
            pin["net"] = fix_net_name(pin.get("net", ""))
        placements.append(q)

    wires = []
    for w in geometry.get("wires", []):
        q = dict(w)
        q["net"] = fix_net_name(q.get("net", ""))
        wires.append(q)

    flags = []
    for f in geometry.get("flags", []):
        q = json.loads(json.dumps(f))
        q["net"] = fix_net_name(q.get("net", ""))
        if q.get("anchor", {}).get("net"):
            q["anchor"]["net"] = fix_net_name(q["anchor"]["net"])
        flags.append(q)

    # Synchronize connectivity pin x/y to exact planner geometry.
    geo_by_ref = {p["designator"]: p for p in placements}
    for comp in out["connectivity"].get("components", []):
        g = geo_by_ref.get(comp.get("ref"))
        if not g:
            continue
        pins = {str(p["number"]): p for p in g["pins"]}
        for pin in comp.get("pins", []):
            gp = pins.get(str(pin["number"]))
            if gp:
                pin["x"] = gp["x"]
                pin["y"] = gp["y"]

    mod = out["modules"][0]
    mod["placements"] = placements
    mod["wires"] = wires
    mod["flags"] = flags
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--composition", default=os.path.join(PLAN, "composition.json"))
    ap.add_argument("--geometry", default=os.path.join(PLAN, "local_geometry.json"))
    ap.add_argument("--netmap", default=os.path.join(PLAN, "layout_plan_input.json.netmap.json"))
    ap.add_argument("--out", default=os.path.join(PLAN, "composition_with_geometry.json"))
    args = ap.parse_args()
    composition = json.load(open(args.composition, encoding="utf-8"))
    geometry = json.load(open(args.geometry, encoding="utf-8"))
    netmap = json.load(open(args.netmap, encoding="utf-8"))
    merged = build(composition, geometry, netmap)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("wrote", os.path.abspath(args.out))
    print("placements:", len(merged["modules"][0]["placements"]),
          "wires:", len(merged["modules"][0]["wires"]),
          "flags:", len(merged["modules"][0]["flags"]),
          "connectivity modules preserved:",
          len(merged["connectivity"].get("modules", [])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
