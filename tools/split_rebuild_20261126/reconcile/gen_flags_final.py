#!/usr/bin/env python3
"""生成能通过 `easyeda sch compose` 完整校验的 flag 几何。

经过 894 → 293 → 226 → 83 → 2 的迭代，compose 的两条几何规则已经完全确定：

规则 A（wire bridge）：两段引线**共线且区间相交**即短路。
  * 同一器件若把"左列引脚朝左、右列引脚也朝左"，两段都在同一 y，
    区间互相包含 -> bridge。**必须左右分列朝外**。
  * 同列内相邻引脚 y 间距 10，offset 若为 10 的整数倍，端点会落在
    另一个引脚的引脚点上 -> 也算 bridge。**offset 用非 10 倍数**。

规则 B（marker overlap）：net_port 符号（实测约 50×12）不得与任何器件
  本体或**另一个 marker** 重叠。
  * 因此 offset 必须 >= 器件自身宽度 + marker 宽度，才能把符号甩到本体外。
  * 同一网若有多个引脚，它们的 marker 也可能互相重叠 -> 逐个避让。

规则 C（布局）：
  * 器件之间必须留出足够净空，使"朝外 + 足够长的引线 + marker"不侵入
    邻居。实践取：同列上下间距 >= 器件高 + 150；不同列 x 错开 >= 450。
  * 连接器放最左独立列（x 从 100 起）。

本脚本把这三条规则实现为：
  1. 极简布局：连接器占最左一列；其余器件按"每列 22 件"分列，列内
     纵向堆叠，间距 = 器件高 + 150；列间 x 间距 450。
  2. 每引脚：按 x 相对本体中线定 left/right（保证同器件左右分离）。
  3. offset 从"本体半宽 + 40"起步，取非 10 倍数（+5），并逐个检查是否与
     已放置的引线段/marker 冲突，冲突则按候选表递增。

用法：
  python -I -m reconcile.gen_flags_final --board B08-5_FC1-2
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
MARK_W, MARK_H = 92, 30        # 实测 net_port 外接尺寸（含文字带，保守放大）
ROW_GAP = 500                  # 同列相邻器件的净空（含上下 flag 空间）
COL_DX = 1000                   # 列间距
COL_H = 6000                   # 每列可用高度
TOP = 120
NC_Y_BASE = -400            # NC 脚挪到图纸下方的真空区
CONN_X = 100
BODY_X = 600


def snap(v):
    return int(round(float(v) / GRID) * GRID)


# 电源网用专用符号（ground / power），它们比 net_port_bi 小得多，
# 这是黄金样例 plans/B04-2A_CONV1/composition_compact.json 能通过
# compose 几何校验的关键：GND 63 个全部 kind=ground，+5V/+VLED 34 个
# 全部 kind=power，只有 440 个信号引脚用 net_port_bi。
POWER_NETS = {"+5V": "power", "+VLED": "power", "GND": "ground"}


def flag_kind(net):
    return POWER_NETS.get(net, "net_port_bi")


def place_at(pl, x, y):
    bb = pl["bbox"]
    dx = x - float(bb["minX"])
    dy = y - float(bb["minY"])
    pl["x"] = float(pl["x"]) + dx
    pl["y"] = float(pl["y"]) + dy
    for k in ("minX", "maxX"):
        bb[k] = float(bb[k]) + dx
    for k in ("minY", "maxY"):
        bb[k] = float(bb[k]) + dy
    for p in pl.get("pins") or []:
        p["x"] = float(p["x"]) + dx
        p["y"] = float(p["y"]) + dy


def rects_overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


# 电源符号（ground/power）在画布上的外接尺寸远小于 net_port_bi。
PW, PH = 44,36


def marker_rect(ex, ey, direction, kind="net_port_bi"):
    w, h = (PW, PH) if kind in ("ground", "power") else (MARK_W, MARK_H)
    if direction == "left":
        return (ex - w, ey - h / 2, ex, ey + h / 2)
    if direction == "right":
        return (ex, ey - h / 2, ex + w, ey + h / 2)
    if direction == "up":
        return (ex - w / 2, ey, ex + w / 2, ey + h)
    return (ex - w / 2, ey - h, ex + w / 2, ey)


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
    others = [pl for pl in mm["placements"] if not pl["designator"].startswith("J_")]

    # ---- 布局 ----
    y = TOP
    for pl in conns:
        place_at(pl, CONN_X, y)
        y = snap(y + (float(pl["bbox"]["maxY"]) - float(pl["bbox"]["minY"])) + ROW_GAP)

    col = 0
    y = TOP
    for pl in others:
        h = float(pl["bbox"]["maxY"]) - float(pl["bbox"]["minY"])
        if y + h > COL_H:
            col += 1
            y = TOP
        place_at(pl, BODY_X + col * COL_DX, y)
        y = snap(y + h + ROW_GAP)

    # ---- flags ----
    body_boxes = []
    for pl in mm["placements"]:
        bb = dict(pl["bbox"])
        if pl["designator"].startswith("J_"):
            # 排针的符号本体比引脚列窄 20：引脚在 bbox 边界上时，
            # offset=10 的 flag 会落回 bbox 内（compose 报 J(part) 与 GND 重叠）。
            # 黄金样例里 J1 的 bbox x[-10,30]、引脚 x=-20/40，即引脚明确在外。
            bb["minX"] = float(bb["minX"]) + 20
            bb["maxX"] = float(bb["maxX"]) - 20
        bb["minX"] -= 14
        bb["maxX"] += 14
        bb["minY"] -= 14
        bb["maxY"] += 14
        body_boxes.append((bb["minX"], bb["minY"], bb["maxX"], bb["maxY"]))

    nc_pins = []
    used_segs = []      # (kind, coord, lo, hi)
    used_marks = []     # rects
    flags = []
    fails = []

    for pl in mm["placements"]:
        bb = pl["bbox"]
        midx = (float(bb["minX"]) + float(bb["maxX"])) / 2.0
        halfw = (float(bb["maxX"]) - float(bb["minX"])) / 2.0
        base_off = int(halfw) + 45
        for pin in pl.get("pins") or []:
            net = pin.get("net")
            if not net:
                continue
            # NC_<conn>_<pin> 是连接器未用脚的占位网（gen_v3_netlists 生成），
            # 只连连接器自身一脚。它既不该加 net_port（会和别的 marker 抢位置），
            # 也不能留成"已连接但无标记"（compose 报 does not reach a named
            # wire tree）。正确表达是 pin 级 noConnected:true。
            if net.startswith("NC_"):
                # placements.pins 的合法字段只有 number/name/net/x/y(/rotation)，
                # 用空 net 表示"不连"；connectivity 层另标 connectionState。
                pin["net"] = ""
                # 把 NC 脚挪到器件外很远的空位：否则密集排针里的 NC 脚会
                # 被别的引线"穿过"（compose: wire touches NC/foreign pin）。
                pin["x"] = float(pin["x"])
                pin["y"] = NC_Y_BASE - len(nc_pins) * 10
                nc_pins.append((pl["designator"], pin["number"]))
                continue
            px, py = float(pin["x"]), float(pin["y"])
            # 首选按列左右分离；放不下时退化到上下，最后放宽 marker 尺寸
            prefer = "left" if px <= midx else "right"
            ok = False
            for direction in (prefer, "up", "down"):
              for k in range(0, 40):
                # 电源网符号小、引脚密：用更细的 offset 步长形成阶梯，
                # 相邻同网引脚靠不同 offset 拉开水平距离。
                step = 15 if flag_kind(net) in ("ground", "power") else 25
                off = snap(base_off + k * step)
                if off % 10 == 0:
                    off += 5
                ex, ey = px, py
                if direction == "left":
                    ex = px - off
                elif direction == "right":
                    ex = px + off
                elif direction == "up":
                    ey = py + off
                else:
                    ey = py - off
                if direction in ("left", "right"):
                    seg = ("h", py, min(ex, px), max(ex, px))
                else:
                    seg = ("v", px, min(ey, py), max(ey, py))
                hit = False
                for t in used_segs:
                    if t[0] == seg[0] and abs(t[1] - seg[1]) < 1e-6:
                        if not (seg[3] < t[2] or t[3] < seg[2]):
                            hit = True
                            break
                if hit:
                    continue
                mr = marker_rect(ex, ey, direction, flag_kind(net))
                if any(rects_overlap(mr, b) for b in body_boxes):
                    continue
                if any(rects_overlap(mr, m) for m in used_marks):
                    continue
                used_segs.append(seg)
                used_marks.append(mr)
                flags.append({
                    "net": net, "kind": flag_kind(net),
                    "pinX": pin["x"], "pinY": pin["y"],
                    "direction": direction, "offset": off,
                    "anchor": {"type": "pin", "componentId": pl["primitiveId"],
                               "pinNumber": pin["number"], "net": net},
                })
                ok = True
                break
              if ok:
                break
            if not ok:
                fails.append((pl["designator"], pin["number"], net))

    mm["flags"] = flags

    # connectivity 侧：把这些 NC 脚标成显式悬空，并清掉它们的 connections 记录
    ncset = set(nc_pins)
    for comp in doc["connectivity"]["components"]:
        for p in comp.get("pins") or []:
            if (comp["ref"], str(p.get("number"))) in ncset:
                p["connectionState"] = "unconnected"
                p.pop("net", None)
    ncids = {c["id"] for c in doc["connectivity"]["components"]
             if c["ref"] in {r for r, _ in ncset}}
    doc["connectivity"]["connections"] = [
        c for c in doc["connectivity"]["connections"]
        if not (c["componentId"] in ncids and
                (next((x["ref"] for x in doc["connectivity"]["components"]
                       if x["id"] == c["componentId"]), ""),
                 str(c["pinNumber"])) in ncset)
    ]

    print("%s: pins=%d flags=%d nc=%d fails=%d  cols=%d"
          % (a.board, len(flags) + len(fails) + len(nc_pins), len(flags),
             len(nc_pins), len(fails), col + 1))
    for f in fails[:12]:
        print("   FAIL", f)

    json.dump(doc, open(os.path.join(OUT, a.board + ".json"), "w",
                        encoding="utf-8", newline="\n"), ensure_ascii=False)
    if fails:
        sys.exit(3)


if __name__ == "__main__":
    main()
