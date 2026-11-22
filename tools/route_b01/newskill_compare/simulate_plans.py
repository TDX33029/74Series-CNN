#!/usr/bin/env python3
"""Offline simulation of new-skill layout plans on a b01 snapshot copy.

NO EDA writes, NO project-file writes. Only reads evidence JSON and writes
simulated snapshots into tools/route_b01/newskill_compare/.
"""
import json, math, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(BASE, "b01_current.json")
REFINE = os.path.join(BASE, "03_refine_dryrun.json")
AUTO = os.path.join(BASE, "04_autoplace_dryrun.json")


def rot_point(px, py, ax, ay, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    rx, ry = px - ax, py - ay
    return (ax + rx * c - ry * s, ay + rx * s + ry * c)


def move_component(comp, new_x, new_y, new_rot=None):
    """Translate anchor, rotate pads/bbox about the NEW anchor, keep AABB of bbox."""
    ax, ay = comp["x"], comp["y"]
    old_rot = comp.get("rotation", 0) or 0
    dx, dy = new_x - ax, new_y - ay
    dtheta = 0 if new_rot is None else ((new_rot - old_rot) % 360)

    comp["x"], comp["y"] = new_x, new_y
    if new_rot is not None:
        comp["rotation"] = new_rot

    # Pads: translate then rotate about the new anchor
    for p in comp.get("pads", []):
        px, py = p["x"] + dx, p["y"] + dy
        if dtheta:
            px, py = rot_point(px, py, new_x, new_y, dtheta)
        p["x"], p["y"] = round(px, 4), round(py, 4)
        pr = p.get("rotation", 0) or 0
        if dtheta:
            p["rotation"] = (pr + dtheta) % 360

    # Bbox: translate corners then rotate, take AABB (conservative for 90/270)
    bb = comp.get("bbox")
    if bb:
        corners = [(bb["minX"] + dx, bb["minY"] + dy),
                   (bb["maxX"] + dx, bb["minY"] + dy),
                   (bb["maxX"] + dx, bb["maxY"] + dy),
                   (bb["minX"] + dx, bb["maxY"] + dy)]
        if dtheta:
            corners = [rot_point(x, y, new_x, new_y, dtheta) for x, y in corners]
        xs = [c[0] for c in corners]; ys = [c[1] for c in corners]
        bb["minX"], bb["maxX"] = round(min(xs), 4), round(max(xs), 4)
        bb["minY"], bb["maxY"] = round(min(ys), 4), round(max(ys), 4)


def load_snapshot():
    with open(SNAP, encoding="utf-8") as f:
        return json.load(f)


def write_snapshot(d, name):
    out = os.path.join(BASE, name)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    print("wrote", out)


def simulate_refine():
    d = load_snapshot()
    comp = {c["designator"]: c for c in d["components"]}
    r = json.load(open(REFINE, encoding="utf-8"))["refine"]
    n = 0
    for step in r.get("steps", []):
        for m in step.get("moves", []):
            c = comp.get(m["designator"])
            if not c:
                continue
            move_component(c, m["toX"], m["toY"])
            n += 1
    print("refine moves applied:", n)
    write_snapshot(d, "b01_refine_sim.json")


def simulate_autoplace():
    d = load_snapshot()
    comp = {c["designator"]: c for c in d["components"]}
    r = json.load(open(AUTO, encoding="utf-8"))
    n = 0
    for m in r.get("moves", []):
        c = comp.get(m["designator"])
        if not c:
            print("  WARN missing comp", m["designator"])
            continue
        move_component(c, m["newX"], m["newY"],
                       m.get("newRot") if m.get("setRot") else None)
        n += 1
    print("auto-place moves applied:", n)
    write_snapshot(d, "b01_autoplace_sim.json")


if __name__ == "__main__":
    simulate_refine()
    simulate_autoplace()
