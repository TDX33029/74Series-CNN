#!/usr/bin/env python3
"""在一块板的可用区域内，为全部 IC 求一个**零重叠**的摆放方案。

方法论（不做假设，全部用实测 bbox）：
  1. 每个 IC 有两种朝向：横放 rot=0 -> (w,h)，竖放 rot=90 -> (h,w)。
  2. 按键把芯片分箱（28脚/20脚/16脚），同箱内可互换。
  3. 分区策略：
     a) 整板"行带"：所有芯片横放，逐行从左往右排。
     b) 整板"列带"：所有芯片竖放，逐列从上往下排。
     c) 左右分区：左侧区域竖放（窄而高），右侧区域横放（宽而矮）。
     d) 上下分区：上部横放，下部竖放。
  4. 每个方案都精确计算每行/列的实际占用，间距按 GAP_X/GAP_Y 硬约束。
  5. 判定：全部芯片装入且互不重叠（矩形不相交）才算可行。

输出：可行的摆放坐标表（每片 IC 的 rot + 中心 x,y），可直接喂给 pcb modify。

用法：
  python -I reconcile/pack_ics.py --model .work/B04-2_model.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import sys

GAP = 40.0          # 器件间最小缝隙（mil）—— 丝印不相接，留出过孔通道
EDGE = 30.0         # 距板框最小距离


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def dims(d, vertical):
    """返回该器件在指定朝向下的 (宽, 高)。"""
    w, h = d["w"], d["h"]
    return (h, w) if vertical else (w, h)


def row_pack(devs, x0, x1, ytop, vertical, gap=GAP):
    """把 devs 横排成行带。返回 (placed, ybottom) 或 (None, None)。

    placed: [{des, vertical, cx, cy, w, h}]
    ytop: 行带顶边 y（从大到小排，因为先放上面）
    """
    placed = []
    y = ytop
    i = 0
    order = sorted(devs, key=lambda d: -dims(d, vertical)[0])
    while i < len(order):
        # 当前行能放几个
        row = []
        used = 0.0
        hmax = 0.0
        while i < len(order):
            d = order[i]
            w, h = dims(d, vertical)
            add = w if not row else gap + w
            if x0 + used + add > x1 + 1e-9:
                break
            row.append((d, w, h))
            used += add
            hmax = max(hmax, h)
            i += 1
        if not row:
            return None, None
        # 放这一行
        x = x0
        for d, w, h in row:
            placed.append({"des": d["des"], "vertical": vertical,
                           "cx": x + w / 2.0, "cy": y - h / 2.0,
                           "w": w, "h": h})
            x += w + gap
        y -= hmax + gap
    return placed, y + gap


def col_pack(devs, x0, y0, y1, vertical, gap=GAP):
    """把 devs 竖排成列带（从左往右列）。返回 (placed, xright)。"""
    placed = []
    x = x0
    i = 0
    order = sorted(devs, key=lambda d: -dims(d, vertical)[1])
    while i < len(order):
        col = []
        used = 0.0
        wmax = 0.0
        while i < len(order):
            d = order[i]
            w, h = dims(d, vertical)
            add = h if not col else gap + h
            if y0 + used + add > y1 + 1e-9:
                break
            col.append((d, w, h))
            used += add
            wmax = max(wmax, w)
            i += 1
        if not col:
            return None, None
        y = y1
        for d, w, h in col:
            placed.append({"des": d["des"], "vertical": vertical,
                           "cx": x + w / 2.0, "cy": y - h / 2.0,
                           "w": w, "h": h})
            y -= h + gap
        x += wmax + gap
    return placed, x - gap


def check_overlap(placed, eps=1e-6):
    """矩形两两相交检测。返回重叠对数及明细。"""
    bad = []
    n = len(placed)
    for i in range(n):
        a = placed[i]
        ax0, ax1 = a["cx"] - a["w"] / 2, a["cx"] + a["w"] / 2
        ay0, ay1 = a["cy"] - a["h"] / 2, a["cy"] + a["h"] / 2
        for j in range(i + 1, n):
            b = placed[j]
            bx0, bx1 = b["cx"] - b["w"] / 2, b["cx"] + b["w"] / 2
            by0, by1 = b["cy"] - b["h"] / 2, b["cy"] + b["h"] / 2
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > eps and oy > eps:
                bad.append((a["des"], b["des"], round(ox, 1), round(oy, 1)))
    return bad


def check_bounds(placed, bx0, by0, bx1, by1, edge=EDGE):
    bad = []
    for p in placed:
        if (p["cx"] - p["w"] / 2 < bx0 + edge - 1e-6 or
                p["cx"] + p["w"] / 2 > bx1 - edge + 1e-6 or
                p["cy"] - p["h"] / 2 < by0 + edge - 1e-6 or
                p["cy"] + p["h"] / 2 > by1 - edge + 1e-6):
            bad.append((p["des"], round(p["cx"] - p["w"] / 2, 1),
                        round(p["cy"] - p["h"] / 2, 1),
                        round(p["cx"] + p["w"] / 2, 1),
                        round(p["cy"] + p["h"] / 2, 1)))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()

    m = json.load(open(a.model, encoding="utf-8"))
    W, H = m["board_w"], m["board_h"]
    bx0 = m["board"]["x0"]
    by0 = m["board"]["y0"]
    bx1 = m["board"]["x1"]
    by1 = m["board"]["y1"]

    ics = [d for d in m["devs"] if d["npin"] >= 14 and d["kind"] != "header"]
    g28 = [d for d in ics if d["npin"] == 28]
    g20 = [d for d in ics if d["npin"] == 20]
    g16 = [d for d in ics if d["npin"] in (14, 16)]

    out("板 %.0f x %.0f mil   IC %d 片 (28脚%d/20脚%d/16脚%d)"
        % (W, H, len(ics), len(g28), len(g20), len(g16)))

    # 排针占用左侧 x 0..HDR
    HDR = 210.0
    x_start = bx0 + HDR
    x_end = bx1 - EDGE
    y_hi = by1 - EDGE
    y_lo = by0 + EDGE

    results = []

    # ---------- 方案 1: 全部横放，行带 ----------
    p, yb = row_pack(ics, x_start, x_end, y_hi, vertical=False)
    if p and yb >= y_lo:
        results.append(("全横放", 0, p))

    # ---------- 方案 2: 全部竖放，列带 ----------
    p, xr = col_pack(ics, x_start, y_lo, y_hi, vertical=True)
    if p and xr <= x_end:
        results.append(("全竖放", 0, p))

    # ---------- 方案 3: 左右分区 ----------
    # 左区竖放（28脚），右区横放（20+16）
    for n_left in (0, 1, 2, 3):
        left = g28[:n_left]
        right = g28[n_left:] + g20 + g16
        xcur = x_start
        placed = []
        ok = True
        if left:
            pl, xr = col_pack(left, xcur, y_lo, y_hi, vertical=True)
            if pl is None or xr > x_end:
                ok = False
            else:
                placed += pl
                xcur = xr + GAP
        if ok:
            pr, yb = row_pack(right, xcur, x_end, y_hi, vertical=False)
            if pr is None or yb < y_lo:
                ok = False
            else:
                placed += pr
        if ok:
            results.append(("左竖28x%d+右横" % n_left, 0, placed))

    # ---------- 方案 4: 上下分区 ----------
    # 上带横放（16脚），下带竖放（28+20）
    for max_rows16 in (2, 3, 4):
        pl16, yb16 = row_pack(g16, x_start, x_end, y_hi, vertical=False)
        if pl16 is None:
            continue
        # 取前 max_rows16 行的芯片
        rows = sorted(set(round(p["cy"], 1) for p in pl16), reverse=True)
        keep_rows = rows[:max_rows16]
        top = [p for p in pl16 if round(p["cy"], 1) in keep_rows]
        rest16 = [d for d in g16
                  if d["des"] not in {p["des"] for p in top}]
        ycut = min(p["cy"] - p["h"] / 2 for p in top) - GAP
        placed = list(top)
        pr, xr2 = col_pack(g28 + g20 + rest16, x_start, y_lo, ycut,
                           vertical=True)
        if pr is not None and xr2 <= x_end:
            placed += pr
            results.append(("上横16x%d行+下竖" % len(keep_rows), 0, placed))

    # ---------- 方案 5: 28脚横放1行 + 其余竖放 ----------
    p28r, yb28 = row_pack(g28, x_start, x_end, y_hi, vertical=False)
    if p28r:
        rows28 = sorted(set(round(p["cy"], 1) for p in p28r), reverse=True)
        for nr in (1, 2):
            keep = rows28[:nr]
            top = [p for p in p28r if round(p["cy"], 1) in keep]
            rest28 = [d for d in g28
                      if d["des"] not in {p["des"] for p in top}]
            ycut = min(p["cy"] - p["h"] / 2 for p in top) - GAP
            pr, xr = col_pack(rest28 + g20 + g16, x_start, y_lo, ycut,
                              vertical=True)
            if pr is not None and xr <= x_end:
                results.append(("上横28x%d行+下竖" % nr, 0, top + pr))

    out("\n候选方案 %d 个" % len(results))
    best = None
    for name, _, pl in results:
        ov = check_overlap(pl)
        bd = check_bounds(pl, bx0, by0, bx1, by1)
        n_v = sum(1 for p in pl if p["vertical"])
        covered = len({p["des"] for p in pl})
        ok = (not ov) and (not bd) and covered == len(ics)
        out("  %-24s 器件%2d 竖放%2d 重叠%d 越界%d %s"
            % (name, covered, n_v, len(ov), len(bd), "OK" if ok else "X"))
        if ok and (best is None or n_v < best[1]):
            best = (name, n_v, pl)
        if ov:
            for x in ov[:4]:
                out("      重叠 %s <-> %s  x%.1f y%.1f" % x)
        if bd:
            for x in bd[:3]:
                out("      越界 %s bbox=(%.0f,%.0f)-(%.0f,%.0f)" % x)

    if not best:
        out("\n!! 所有方案都不可行")
        return 2

    name, n_v, pl = best
    out("\n选定方案: %s  (竖放 %d 片)" % (name, n_v))
    pl.sort(key=lambda p: (-p["cy"], p["cx"]))
    out("%-9s %-5s %9s %9s %7s %7s"
        % ("des", "rot", "cx", "cy", "w", "h"))
    for p in pl:
        out("%-9s %-5s %9.1f %9.1f %7.0f %7.0f"
            % (p["des"], 90 if p["vertical"] else 0,
               p["cx"], p["cy"], p["w"], p["h"]))

    if a.json:
        json.dump({"scheme": name, "placed": pl},
                  open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
