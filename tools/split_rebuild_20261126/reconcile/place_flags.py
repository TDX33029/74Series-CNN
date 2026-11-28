#!/usr/bin/env python3
"""逐引脚自适应生成 net_port flag：为每个引脚在 (direction, offset) 上搜索
一个不与任何已有引线/器件/marker 冲突的位置。

设计依据（来自已通过 compose 的黄金样例
`plans/B04-2A_CONV1/composition_compact.json`）：
  * 537 个 flag 的 direction 分布 left 253 / right 240 / up 23 / down 21，
    offset 从 10 到 240 各不相同 —— 正确做法是"每引脚独立择向择长"。
  * 连接器（2x32 双列）放在图纸最左（x 可负），左列朝 left、右列朝 right，
    同列 offset 从 10 起按需递增。它的引脚密排在 bbox 左右外侧，
    任何"朝内"方向都会横穿全板，所以必须整体挪到最左并留净空。

冲突模型（对应 compose 的两类报错）：
  * wire bridge：两段引线共线且区间相交。
  * marker overlap：net_port 符号压在任何器件 bbox 上。

用法：
  python -I -m reconcile.place_flags --board B08-5_FC1-2
输出：
  v3_compositions_ok/<board>.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_compositions_ok")

GRID = 5
MARK_W, MARK_H = 30, 14        # net_port 符号外接尺寸（含文字带）
PIN_STUB = 10                  # 引脚自身短线长度
CONN_SHIFT = 260               # 连接器净空：其他器件整体右移量
OFFSETS = [10, 15, 20, 25, 30, 35, 45, 55, 70, 85,
           100, 120, 140, 160, 180, 200, 225, 250]


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def seg_h(y, x1, x2):
    return ("h", round(y, 3), min(x1, x2), max(x1, x2))


def seg_v(x, y1, y2):
    return ("v", round(x, 3), min(y1, y2), max(y1, y2))


def segs_conflict(a, b):
    if a[0] != b[0] or a[1] != b[1]:
        return False
    return not (a[3] < b[2] or b[3] < a[2])


def marker_rect(ex, ey, direction):
    if direction == "left":
        return (ex - MARK_W, ey - MARK_H / 2, ex, ey + MARK_H / 2)
    if direction == "right":
        return (ex, ey - MARK_H / 2, ex + MARK_W, ey + MARK_H / 2)
    if direction == "up":
        return (ex - MARK_W / 2, ey, ex + MARK_W / 2, ey + MARK_H)
    return (ex - MARK_W / 2, ey - MARK_H, ex + MARK_W / 2, ey)


def overlap(r, bb):
    return not (r[2] <= bb["minX"] or bb["maxX"] <= r[0] or
                r[3] <= bb["minY"] or bb["maxY"] <= r[1])


def pin_side(pl, pin):
    bb = pl["bbox"]
    px, py = float(pin["x"]), float(pin["y"])
    d = {"left": abs(px - float(bb["minX"])),
         "right": abs(px - float(bb["maxX"])),
         "down": abs(py - float(bb["minY"])),
         "up": abs(py - float(bb["maxY"]))}
    return sorted(d, key=lambda k: d[k])


def eff_boxes(mm):
    """器件外框，扩到覆盖全部引脚，再加引脚短线。"""
    out = []
    for pl in mm["placements"]:
        bb = dict(pl["bbox"])
        for p in pl.get("pins") or []:
            bb["minX"] = min(float(bb["minX"]), float(p["x"]))
            bb["maxX"] = max(float(bb["maxX"]), float(p["x"]))
            bb["minY"] = min(float(bb["minY"]), float(p["y"]))
            bb["maxY"] = max(float(bb["maxY"]), float(p["y"]))
        bb["minX"] = float(bb["minX"]) - PIN_STUB
        bb["maxX"] = float(bb["maxX"]) + PIN_STUB
        out.append(bb)
    return out


def place_one(pl, pin, boxes, used_segs, box_of, prefer=None):
    """给单个引脚找不冲突的 (direction, offset)。成功则写入 used_segs 并返回 flag。"""
    px, py = float(pin["x"]), float(pin["y"])
    order = ([prefer] if prefer else []) + pin_side(pl, pin)
    seen = set()
    for direction in order:
        if direction in seen:
            continue
        seen.add(direction)
        for off in OFFSETS:
            ex, ey = px, py
            if direction == "left":
                ex = px - off
            elif direction == "right":
                ex = px + off
            elif direction == "up":
                ey = py + off
            else:
                ey = py - off
            seg = (seg_h(py, px, ex) if direction in ("left", "right")
                   else seg_v(px, py, ey))
            if any(segs_conflict(seg, s) for s in used_segs):
                continue
            mr = marker_rect(ex, ey, direction)
            # 只与"别的器件"比较，自己的本体允许被自己的引线穿过
            if any(overlap(mr, bb) for i, bb in enumerate(boxes)
                   if i != box_of):
                continue
            used_segs.append(seg)
            return {
                "net": pin["net"], "kind": "net_port_bi",
                "pinX": pin["x"], "pinY": pin["y"],
                "direction": direction, "offset": off,
                "anchor": {"type": "pin", "componentId": pl["primitiveId"],
                           "pinNumber": pin["number"], "net": pin["net"]},
            }
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    doc = json.load(open(os.path.join(SRC, a.board + ".json"), encoding="utf-8"))
    doc["connectivity"]["projectId"] = "86c1d8c59be2462ebb49fab075a5c297"
    doc["connectivity"]["documentId"] = "e4620f23d743e5a7"
    mm = doc["modules"][0]

    conns = [pl for pl in mm["placements"] if pl["designator"].startswith("J_")]

    # 1) 给连接器腾出最左侧净空：其他器件整体右移
    if conns:
        for pl in mm["placements"]:
            if pl["designator"].startswith("J_"):
                continue
            pl["x"] = snap(float(pl["x"]) + CONN_SHIFT)
            for k in ("minX", "maxX"):
                pl["bbox"][k] = snap(float(pl["bbox"][k]) + CONN_SHIFT)
            for p in pl.get("pins") or []:
                p["x"] = snap(float(p["x"]) + CONN_SHIFT)

    boxes = eff_boxes(mm)
    idx_of = {pl["primitiveId"]: i for i, pl in enumerate(mm["placements"])}

    used_segs = []
    flags = []
    fails = []

    # 2) 连接器先放（同列统一方向，由近到远 offset）
    for pl in conns:
        mid = (float(pl["bbox"]["minX"]) + float(pl["bbox"]["maxX"])) / 2.0
        # 左列自下而上、右列自下而上，避免同列 offset 相互挤压
        col = {}
        for pin in pl.get("pins") or []:
            if not pin.get("net"):
                continue
            side = "left" if float(pin["x"]) <= mid else "right"
            col.setdefault(side, []).append(pin)
        for side in ("left", "right"):
            for pin in sorted(col.get(side, []), key=lambda p: -float(p["y"])):
                f = place_one(pl, pin, boxes, used_segs, idx_of[pl["primitiveId"]],
                              prefer=side)
                if f:
                    flags.append(f)
                else:
                    fails.append((pl["designator"], pin["number"], pin["net"]))

    # 3) 其余器件按"引脚多者先占位"排序
    tasks = []
    for pl in mm["placements"]:
        if pl["designator"].startswith("J_"):
            continue
        for pin in pl.get("pins") or []:
            if pin.get("net"):
                tasks.append((pl, pin))
    tasks.sort(key=lambda t: t[0]["designator"])

    for pl, pin in tasks:
        f = place_one(pl, pin, boxes, used_segs, idx_of[pl["primitiveId"]])
        if f:
            flags.append(f)
        else:
            fails.append((pl["designator"], pin["number"], pin["net"]))

    mm["flags"] = flags
    total = len(flags) + len(fails)
    print("%s: pins=%d flags=%d fails=%d" % (a.board, total, len(flags), len(fails)))
    for f in fails[:15]:
        print("   FAIL pin", f)

    json.dump(doc, open(os.path.join(OUT, a.board + ".json"), "w",
                        encoding="utf-8", newline="\n"), ensure_ascii=False)
    if fails:
        sys.exit(3)


if __name__ == "__main__":
    main()
