#!/usr/bin/env python3
"""补齐 composition 里器件的缺失引脚，使其引脚集与库器件一致。

背景：
  connectivity IR 只记录"有网络连接"的引脚；未连接的引脚（NC）不出现。
  但 `sch compose` 要求每个器件的引脚集与库 device 的符号引脚集一致，
  否则报 `<ref> pin set differs from IR`。

做法：
  * 以 `v3_library_pins.json`（由 reconcile/fetch_library_pins.py 从
    `easyeda lib device get` + 符号定义离线汇总）为准，按 deviceUuid 取
    该器件的完整引脚表 (number, name)
  * 对 composition 里每个器件：缺的引脚补进 connectivity.pins 与
    modules[].placements[].pins，坐标放在器件 anchor 附近（沿 bbox 左侧
    竖直排开），net 留空（= 未连接），并加 no-connect 语义
  * 补出来的引脚净为空字符串，不会被 net-labels 门要求连到标记

引脚坐标策略：
  缺失引脚按序号排序后，从 bbox 左下角起、沿左边缘每 10 raw 放一个，
  与既有引脚坐标不重合（避免 zero-length-wire / bridge）。

用法：
  python -I -m reconcile.fill_missing_pins
输入：  v3_compositions_laid/<board>.json
        v3_library_pins.json
输出：  v3_compositions_full/<board>.json
"""
from __future__ import annotations

import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
IN = os.path.join(ROOT, "v3_compositions_laid")
OUT = os.path.join(ROOT, "v3_compositions_full")
LIB = os.path.join(ROOT, "v3_library_pins.json")

GRID = 5
STEP = 10


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def main():
    if not os.path.isfile(LIB):
        raise SystemExit("缺 %s，请先跑 reconcile/fetch_library_pins.py" % LIB)
    lib = json.load(open(LIB, encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)

    files = []
    for p in sorted(glob.glob(os.path.join(IN, "*.json"))):
        base = os.path.basename(p)
        if base.startswith("_") or os.path.getsize(p) == 0:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            continue
        files.append(p)

    tot_add = 0
    unknown = set()
    for path in files:
        board = os.path.basename(path)[:-5]
        doc = json.load(open(path, encoding="utf-8"))
        mod = doc["modules"][0]
        # ref -> placement
        pl_by_ref = {pl["designator"]: pl for pl in mod["placements"]}
        conn_by_ref = {c["ref"]: c for c in doc["connectivity"]["components"]}

        added = 0
        for ref, comp in conn_by_ref.items():
            du = (comp.get("device") or {}).get("deviceUuid") or ""
            spec = lib.get(du)
            if not spec:
                unknown.add((ref, du))
                continue
            want = {str(p["number"]): p.get("name", p["number"]) for p in spec["pins"]}
            pl = pl_by_ref.get(ref)
            if not pl:
                continue
            comp_pins = {str(p.get("number")): p for p in comp.get("pins") or []}
            place_pins = {str(p.get("number")): p for p in pl.get("pins") or []}

            # 1) 先把两侧都有的引脚坐标对齐到 placement 侧（placement 是几何真值）
            for num, pp in place_pins.items():
                cp = comp_pins.get(num)
                if cp is not None:
                    cp["x"] = pp.get("x")
                    cp["y"] = pp.get("y")
                    if pp.get("name"):
                        cp["name"] = pp["name"]

            # 2) 找出真正缺失的引脚（两侧都没有的，或只有一侧有的）
            only_place = sorted(set(place_pins) - set(comp_pins),
                                key=lambda s: int(s) if s.isdigit() else 0)
            only_comp = sorted(set(comp_pins) - set(place_pins),
                               key=lambda s: int(s) if s.isdigit() else 0)
            missing_all = sorted(set(want) - set(place_pins) - set(comp_pins),
                                 key=lambda s: int(s) if s.isdigit() else 0)

            bb = pl.get("bbox") or {}
            xs = [float(q["x"]) for q in place_pins.values()] or [float(pl["x"])]
            ys = [float(q["y"]) for q in place_pins.values()] or [float(pl["y"])]
            for k in ("minX", "maxX"):
                if k in bb:
                    xs.append(float(bb[k]))
            for k in ("minY", "maxY"):
                if k in bb:
                    ys.append(float(bb[k]))
            left = snap(min(xs))
            right = snap(max(xs))
            splay = max(float(bb.get("minY", min(ys))) - 40, 40)

            def add_both(num, px, py):
                nm = want.get(num, num)
                if num not in comp_pins:
                    comp["pins"].append({"number": num, "name": nm,
                                         "x": px, "y": py,
                                         "connectionState": "unconnected"})
                    comp_pins[num] = comp["pins"][-1]
                if num not in place_pins:
                    pl.setdefault("pins", []).append({"number": num, "name": nm,
                                                     "net": "", "x": px, "y": py})
                    place_pins[num] = pl["pins"][-1]

            # placement 独有 -> 补到 comp
            for num in only_place:
                pp = place_pins[num]
                if num not in comp_pins:
                    comp["pins"].append({"number": num, "name": pp.get("name", num),
                                         "x": pp.get("x"), "y": pp.get("y"),
                                         "connectionState": "unconnected"})
            # comp 独有 -> 补到 placement
            for num in only_comp:
                cp = comp_pins[num]
                if num not in place_pins:
                    pl.setdefault("pins", []).append({
                        "number": num, "name": cp.get("name", num), "net": "",
                        "x": cp.get("x"), "y": cp.get("y")})
            # 两侧都缺 -> 新补（沿左侧外扩，避免与既有引脚重合）
            for i, num in enumerate(missing_all):
                add_both(num, left, snap(splay - i * STEP))

            added += len(only_place) + len(only_comp) + len(missing_all)

        json.dump(doc, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"), ensure_ascii=False)
        tot_add += added
        if added:
            print("  %-22s added=%3d" % (board, added))

    print("\n共补 %d 个引脚；%d 块板" % (tot_add, len(files)))
    if unknown:
        print("!! 库引脚未知的器件 %d 个（前 10）：" % len(unknown))
        for u in list(unknown)[:10]:
            print("   ", u)


if __name__ == "__main__":
    main()
