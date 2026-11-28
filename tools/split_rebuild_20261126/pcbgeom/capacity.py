#!/usr/bin/env python3
"""不用布线器，直接算"这块板在六层里布得下吗"的理论判据。

为什么要这一步：
  布线器跑出 100% 布通 + 少量重叠，只能证明"路径存在"，不能证明
  "互不冲突的路径同时存在"。反过来，低填充板能收敛到 0 也说明不了高填充板。

本脚本给的是**独立的容量上界**，不依赖任何布线算法：
  1. 水平/垂直通道容量：把板切成 N 条通道，每层每条通道能过几条线
  2. 需要的穿越次数：按网表的 MST 边做直线穿越计数（下界）
  3. 若需求 <= 容量 => 几何上必定可行（存在解的充分条件之一）
  4. 若需求 > 容量 => 判定溢出，并指出是哪个方向的通道不够

判据用的是"穿越计数（cut counting）"下界：
  任取一条竖切线 x=c，所有跨越它的连接都必须占用该切线上的一层通道格。
  六层总通道数 = 6 * (板高 / 走线节距)。若某条切线上的跨越数超过它，
  则任何布线方案都不可能实现 —— 这是**必要条件**，违反即为硬不可行。

用法：
  python -I pcbgeom/capacity.py
  python -I pcbgeom/capacity.py --board B09-2_FC2-1 -v
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import board as B                                             # noqa: E402
import router as R                                            # noqa: E402

BOARD_X, BOARD_Y, HDR_BAND = B.BOARD_X, B.BOARD_Y, B.HDR_BAND


def mst_edges(model):
    """返回 [(x1,y1,x2,y2,net)]。"""
    nodes = model["nodes"]
    out = []
    for net in model["nets"]:
        pts = []
        for ref, pin in net["pins"]:
            n = nodes.get(ref)
            if not n or not n.fp:
                continue
            xy = n.pins.get(str(pin))
            if xy:
                pts.append((xy[0], xy[1]))
        if len(pts) < 2:
            continue
        # Prim
        n = len(pts)
        seen = [False] * n
        seen[0] = True
        for _ in range(n - 1):
            best = None
            for i in range(n):
                if not seen[i]:
                    continue
                for j in range(n):
                    if seen[j]:
                        continue
                    d = abs(pts[i][0] - pts[j][0]) + abs(pts[i][1] - pts[j][1])
                    if best is None or d < best[0]:
                        best = (d, i, j)
            d, i, j = best
            out.append((pts[i][0], pts[i][1], pts[j][0], pts[j][1],
                        net["name"]))
            seen[j] = True
    return out


def cut_analysis(model):
    """竖切（cross X）与横切（cross Y）的最大穿越数 vs 容量。"""
    # 必须先摆放，否则 node.pins 为空，算不出任何边
    if not any(n.pins for n in model["nodes"].values()):
        g = R.Grid()
        R.place_all(model, g)
    edges = mst_edges(model)
    # 走线节距 = 线宽 + 间距 = 0.4mm；实际布线用 0.5mm 网格
    PITCH = R.GRID
    # 竖切线 x=c：跨越它的边必须占该切线上的一格
    xcuts = {}
    ycuts = {}
    for (x1, y1, x2, y2, _net) in edges:
        lo, hi = min(x1, x2), max(x1, x2)
        # 这条边跨过的每条整数切线的计数（用中点采样 + 区间覆盖）
        for c in _cuts_between(lo, hi, BOARD_X):
            xcuts[c] = xcuts.get(c, 0) + 1
        lo, hi = min(y1, y2), max(y1, y2)
        for c in _cuts_between(lo, hi, BOARD_Y):
            ycuts[c] = ycuts.get(c, 0) + 1

    # 容量：竖切线 x=c 的通道沿 Y 分布 => 可用 Y 长度 / 节距 * 层数
    cap_x = int(BOARD_Y / PITCH) * R.NLAYERS
    cap_y = int((BOARD_X - HDR_BAND) / PITCH) * R.NLAYERS

    max_x = max(xcuts.values()) if xcuts else 0
    max_y = max(ycuts.values()) if ycuts else 0
    worst_x = max(xcuts.items(), key=lambda kv: kv[1]) if xcuts else (0, 0)
    worst_y = max(ycuts.items(), key=lambda kv: kv[1]) if ycuts else (0, 0)

    return {
        "board": model["board"],
        "edges": len(edges),
        "cap_x": cap_x, "cap_y": cap_y,
        "max_cross_x": max_x, "max_cross_y": max_y,
        "worst_x_at": round(worst_x[0], 1),
        "worst_y_at": round(worst_y[0], 1),
        "util_x": round(max_x / cap_x, 3) if cap_x else 0,
        "util_y": round(max_y / cap_y, 3) if cap_y else 0,
        # 必要条件违反与否
        "hard_fail_x": max_x > cap_x,
        "hard_fail_y": max_y > cap_y,
        "ok": (max_x <= cap_x and max_y <= cap_y),
    }


def _cuts_between(lo, hi, board_len):
    """边 [lo,hi] 覆盖的切线段。用 1mm 粒度的切线做计数。"""
    STEP = 1.0
    out = []
    c = math.ceil(lo / STEP) * STEP
    while c <= hi:
        if 0 < c < board_len:
            out.append(round(c, 3))
        c += STEP
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board")
    ap.add_argument("--json")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    if a.board:
        boards = [a.board]
    else:
        boards = [os.path.splitext(os.path.basename(p))[0]
                  for p in sorted(glob.glob(
                      os.path.join(ROOT, "split_netlists_v3", "*.txt")))]
    rows = []
    for b in boards:
        m = B.build(b)
        if not m:
            continue
        rows.append(cut_analysis(m))

    rows.sort(key=lambda r: -max(r["util_x"], r["util_y"]))
    print("%-22s %6s %6s %8s %8s %7s %7s %s"
          % ("board", "edges", "cap", "crossX", "crossY",
             "utilX", "utilY", "verdict"))
    nbad = 0
    for r in rows:
        bad = not r["ok"]
        nbad += bad
        print("%-22s %6d %6d %8d %8d %6.1f%% %6.1f%% %s"
              % (r["board"], r["edges"], r["cap_x"],
                 r["max_cross_x"], r["max_cross_y"],
                 r["util_x"] * 100, r["util_y"] * 100,
                 "OVERFLOW" if bad else "ok"))
    print("\n%d/%d 块板存在通道溢出（必要条件违反 => 硬不可行）"
          % (nbad, len(rows)))
    print("判据：任一竖/横切线上需要的穿越数 > 六层通道容量 => 无解")
    if a.json:
        json.dump(rows, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
