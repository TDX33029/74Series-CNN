#!/usr/bin/env python3
"""Offline helper: inject an existing plan's copper into a board dump so
route_targeted.py's build_seed() treats those nets as protected obstacles.
Used only for a recovery pass on failed nets. No EDA access.
"""
import json
import sys

LAYERS = [1, 2, 15, 16, 17, 18]

board_path, plan_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
dump = json.load(open(board_path, encoding="utf-8"))
plan = json.load(open(plan_path, encoding="utf-8"))

lines = []
vias = []
for entry in plan:
    net = entry["net"]
    for ln in entry.get("lines", []):
        lines.append({
            "net": net,
            "layer": LAYERS[ln["Layer"]],
            "startX": ln["X1"], "startY": ln["Y1"],
            "endX": ln["X2"], "endY": ln["Y2"],
        })
    for xy in entry.get("vias", []):
        vias.append({"net": net, "x": xy[0], "y": xy[1]})

cu = dump.setdefault("copper", {})
cu["lines"] = list(cu.get("lines") or []) + lines
cu["vias"] = list(cu.get("vias") or []) + vias
json.dump(dump, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
print("augmented board: %d lines %d vias from %d plan nets -> %s"
      % (len(lines), len(vias), len(plan), out_path))
