"""Generate an `sch apply` playbook that builds one split-rebuild schematic.

Uses typed actions with batch:allowed:
  - schematic.component.place   (real device UUID from composition)
  - schematic.power.connect_pin (net_label flag on every physical pin)

Net names come from the authoritative Protel2 split netlist (hierarchy-qualified
global names must stay identical across boards).  Placement coordinates come
from the composition geometry module, laid out on a compact grid.

Purely offline.  Run:
    python -I gen_sch_playbook.py <board> [--limit N] [--out path]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = os.path.join(HERE, "plans")
sys.path.insert(0, HERE)
from apply_board import parse_netlist  # noqa: E402

LIB = "0819f05c4eef4c71ace90d822a990e87"
DOC = "e4620f23d743e5a7"

GX0, GY0 = 80, 780
PITCH_X, PITCH_Y, COLS = 110, 60, 9


def netlist_path(board):
    p = os.path.join(HERE, "split_netlists", board + ".txt")
    if os.path.exists(p):
        return p
    return os.path.join(HERE, "split_netlists", board.split("_")[0] + ".txt")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board")
    ap.add_argument("--limit", type=int, default=0, help="only first N components")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    cx = json.load(open(os.path.join(PLANS, a.board, "composition.json"),
                        encoding="utf-8"))["connectivity"]
    comps = cx["components"]
    pin_nets = parse_netlist(netlist_path(a.board))
    # header ref normalization (netlist uses J_B0xxx; composition uses J1)
    hdr = [r for r in pin_nets if r.startswith("J_")]
    if hdr and "J1" not in pin_nets:
        pin_nets["J1"] = pin_nets[hdr[0]]

    if a.limit:
        comps = comps[:a.limit]

    steps = []
    for i, c in enumerate(comps):
        ref = c["ref"]
        x = GX0 + (i % COLS) * PITCH_X
        y = GY0 - (i // COLS) * PITCH_Y
        steps.append({
            "id": "place-%s" % ref,
            "action": "schematic.component.place",
            "payload": {
                "libraryUuid": c["device"]["libraryUuid"],
                "uuid": c["device"]["deviceUuid"],
                "x": x, "y": y,
                "rotation": 0,
                "designator": ref,
            },
        })
        for num, net in sorted(pin_nets.get(ref, {}).items(),
                               key=lambda kv: (len(kv[0]), kv[0])):
            if not net:
                continue
            steps.append({
                "id": "conn-%s-%s" % (ref, num),
                "action": "schematic.power.connect_pin",
                "payload": {
                    "pin": "%s:%s" % (ref, num),
                    "kind": "net_label",
                    "net": net,
                },
            })

    playbook = {
        "version": 1,
        "meta": {
            "name": "split-rebuild schematic %s" % a.board,
            "project": "74CNN-BRD",
        },
        "steps": steps,
    }
    out = a.out or os.path.join(PLANS, a.board, "sch_playbook.json")
    json.dump(playbook, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", out, "steps", len(steps),
          "places", sum(1 for s in steps if s["action"].endswith("place")),
          "connects", sum(1 for s in steps if s["action"].endswith("connect_pin")))


if __name__ == "__main__":
    main()
