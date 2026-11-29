#!/usr/bin/env python3
"""B04 PCB 布局 —— 真实封装尺寸装箱，横竖混排寻优。

关键点：
  1. 用 geom_real.json 的真实 bbox，不用原理图/规划器的视觉坐标
     （规划器按单元装箱，LED 组的 Q/R 会挤在同一格；原理图坐标 x10 后
     比板框大 3~7 倍）
  2. 板面分区：顶部/底部各 435 mil 给连接器（J1/J2 顶正反成对，
     J3/J4 底正反成对），中间是器件区
  3. 每块板尝试两种策略，取行高更省的：
        A 全部横放（宽度优先）
        B 大件竖放、小件横放（高度换宽度）
  4. 货架装箱保证零重叠：行高 = 该行最高件，行内按宽度累加

用法：
  python -I reconcile/pcb_layout.py --all
  python -I reconcile/pcb_layout.py --board 1
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")

BOARD_W = 3937
BOARD_H = 3228
CONN_ZONE = 435
EDGE = 40
GAP = 40
BIG = 600          # 边长超过这个算大件，可以竖放


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def shelf(items, avail_w):
    """货架装箱。items 需含 w/h。返回 rows（每行是 item 列表）。"""
    its = sorted(items, key=lambda z: (-z["h"], -z["w"], z["ref"]))
    rows, cur, cur_w = [], [], 0
    for it in its:
        need = it["w"] + (GAP if cur else 0)
        if cur and cur_w + need > avail_w:
            rows.append(cur)
            cur, cur_w = [it], it["w"]
        else:
            cur.append(it)
            cur_w += need
    if cur:
        rows.append(cur)
    return rows


def total_height(rows):
    return sum(max(z["h"] for z in r) + GAP for r in rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    geom = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))

    bnos = range(1, len(build["boards"]) + 1) if (a.all or a.board == 0) else [a.board]
    avail_w = BOARD_W - 2 * EDGE
    avail_h = BOARD_H - 2 * CONN_ZONE
    log("板面 %dx%d，连接器区上下各 %d，器件区 %dx%d"
        % (BOARD_W, BOARD_H, CONN_ZONE, avail_w, avail_h))
    log("")

    summary = []
    for bno in bnos:
        bd = build["boards"][bno - 1]

        base = []
        for x in bd["front"] + bd["back"]:
            g = geom.get(x["fp"], {})
            w0 = int(math.ceil(g.get("w0", 300)))
            h0 = int(math.ceil(g.get("h0", 150)))
            w9 = int(math.ceil(g.get("w90", h0)))
            h9 = int(math.ceil(g.get("h90", w0)))
            base.append({"ref": x["ref"], "kind": x["kind"], "fp": x["fp"],
                         "w0": w0, "h0": h0, "w9": w9, "h9": h9})

        # 策略 A：全部横放
        A = [{"ref": z["ref"], "kind": z["kind"], "fp": z["fp"],
              "w": z["w0"], "h": z["h0"], "rot": 0} for z in base]
        rowsA = shelf(A, avail_w)
        hA = total_height(rowsA)

        # 策略 B：大件竖放
        B = []
        for z in base:
            if max(z["w0"], z["h0"]) >= BIG:
                B.append({"ref": z["ref"], "kind": z["kind"], "fp": z["fp"],
                          "w": z["w9"], "h": z["h9"], "rot": 90})
            else:
                B.append({"ref": z["ref"], "kind": z["kind"], "fp": z["fp"],
                          "w": z["w0"], "h": z["h0"], "rot": 0})
        rowsB = shelf(B, avail_w)
        hB = total_height(rowsB)

        if hA <= hB:
            rows, hh, tag = rowsA, hA, "A全横"
        else:
            rows, hh, tag = rowsB, hB, "B大件竖"

        ok = hh <= avail_h
        log("板%-2d 器件 %-3d  策略%-7s 行 %-2d  行高 %4d/%-4d (%5.1f%%)  %s"
            % (bno, len(base), tag, len(rows), hh, avail_h,
               100.0 * hh / avail_h, "OK" if ok else "!! 溢出 %d" % (hh - avail_h)))
        if not ok and tag == "A全横":
            log("      竖放策略也行不通（%d），需缩间距或旋转更多件" % hB)

        # 落坐标
        y_top = BOARD_H - CONN_ZONE
        y = y_top
        out = []
        for r in rows:
            rh = max(z["h"] for z in r)
            y -= rh
            x = EDGE
            for it in r:
                out.append({"ref": it["ref"], "kind": it["kind"], "fp": it["fp"],
                            "x": int(x + it["w"] // 2), "y": int(y + rh // 2),
                            "w": it["w"], "h": it["h"], "rot": it["rot"]})
                x += it["w"] + GAP
            y -= GAP

        p = os.path.join(AUTH, "pcb_b%d.json" % bno)
        json.dump({"board": bno, "parts": out, "rows": len(rows),
                   "total_h": hh, "avail": [avail_w, avail_h],
                   "strategy": tag},
                  open(p, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        summary.append((bno, len(base), tag, hh, avail_h, ok))

    log("")
    bad = [x for x in summary if not x[5]]
    log("合计 %d 板，%d 板行高溢出" % (len(summary), len(bad)))
    if bad:
        log("溢出: %s" % [(x[0], x[3] - x[4]) for x in bad])
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
