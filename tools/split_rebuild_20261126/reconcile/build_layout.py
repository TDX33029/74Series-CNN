#!/usr/bin/env python3
"""重新计算每块板的真实器件几何，并按满宽 + 自动分页重新排版。

为什么需要重写（不是修补 relayout_placements.py）：
  旧脚本 `relayout_placements.py:129-137` 把**旧 bbox 的角点**也放进
  min/max 里，而旧 bbox 每轮都被移动过；叠加 `None` 引脚被兜底成 anchor，
  bbox 会逐轮膨胀。实测 B08-5_FC1-1 的 U9130 报出 590×2270（真实 DIP-14
  只有 ~110×150），于是 shelf packing 算出需要 4660 高（图纸只有 1430），
  44 块板布局全部越界。

本脚本的做法：
  1. **丢弃旧 bbox**，只按引脚真实相对偏移重建器件占用框
  2. 缺坐标的引脚（1.9%）按 DIP 惯例补齐：双列、间距 10、左右交替
  3. 满宽打包（用满 2320 raw 宽度，而不是只占 700）
  4. 起点 y=230，避开顶部 198 的标题栏禁区
  5. 装不下的板自动切页，输出 pages:[{rows:[...]}] 供落地器逐页执行

输出：v3_layout_final/<board>.json
  {
    "board": ...,
    "sheet": {"x0","y0","x1","y1"},
    "pages": [ {"index":0, "placements":[ {designator,x,y,w,h,pins:[...]} ] } ]
  }

用法：
  python -I -m reconcile.build_layout
  python -I -m reconcile.build_layout --board B08-5_FC1-2
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_layout_final")
NETDIR = os.path.join(ROOT, "split_netlists_v3")

GRID = 5
# 图纸实测 bbox（`sch list --include-bbox` 的 sheet 图元）：
#   Drawing-Symbol_A4  ->  x∈[0,1170] y∈[0,825]
# 之前按 2338×1652 布局，导致 autoconnect 大面积报
# "label leaves the usable sheet area (hard reject)"。
# isometric 缓冲：标题栏在顶部约 60，四边各留 ~35 给标记。
SHEET_X0, SHEET_X1 = 40, 1130
SHEET_Y0, SHEET_Y1 = 200, 760   # 上下各留 ~60 给标记（画布 0..825，标题栏占顶部）
# 每个引脚都要甩一段引线 + 一个 net_port 标记（渲染宽约 50-90 raw）。
# 器件之间必须留出两侧标记的空间，否则会碰撞或越界。
GAP_X, GAP_Y = 150, 80
# A4 实测：11 器件 + 152 条导线后标记饱和，再连就全报碰撞。
# 把单页连接数压到 60，给标记留足空间。
MAX_CONN = 60

CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def netlist_parttypes(board):
    p = os.path.join(NETDIR, board + ".txt")
    out = {}
    if not os.path.isfile(p):
        return out
    import re
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out


def dip_pin_offsets(npins):
    """按 DIP 惯例生成引脚相对偏移：左列从上到下 1..n/2，右列从下到上。

    间距取 10 raw（EasyEDA DIP 符号标准）。引脚在符号本体外侧，
    左列 x=-70，右列 x=+70。
    """
    if npins <= 1:
        return [("1", -70, 0)]
    half = (npins + 1) // 2
    top = (half - 1) * 10 / 2.0
    out = []
    for i in range(half):
        out.append((str(i + 1), -70, snap(top - i * 10)))
    for i in range(npins - half):
        out.append((str(half + i + 1), 70, snap(-top + i * 10)))
    return out


def rebuild_pins(pl, npins_hint):
    """返回 (pins, w, h)：pins 为 [{'number','name','net','dx','dy'}]。"""
    raw = pl.get("pins") or []
    good = [p for p in raw
            if p.get("x") is not None and p.get("y") is not None]
    # 相对偏移 = 引脚坐标 - anchor
    ax, ay = float(pl["x"]), float(pl["y"])
    rel = {}
    for p in good:
        rel[str(p["number"])] = (float(p["x"]) - ax, float(p["y"]) - ay)

    # 缺坐标的引脚：按 DIP 惯例补，编号取缺失的那些
    missing = [str(p["number"]) for p in raw if str(p["number"]) not in rel]
    if missing:
        n = max(len(raw), npins_hint or len(raw))
        synth = dict((num, (dx, dy)) for num, dx, dy in dip_pin_offsets(n))
        for num in missing:
            if num in synth:
                rel[num] = synth[num]

    if not rel:
        # 完全无几何：给一个最小方块
        rel = {"1": (-70, 0), "2": (70, 0)}

    xs = [v[0] for v in rel.values()]
    ys = [v[1] for v in rel.values()]
    w = max(xs) - min(xs) + 20
    h = max(ys) - min(ys) + 20

    pins = []
    seen = set()
    for p in raw:
        num = str(p["number"])
        if num in seen:
            continue
        seen.add(num)
        dx, dy = rel.get(num, (0.0, 0.0))
        pins.append({"number": num, "name": p.get("name", num),
                     "net": p.get("net") or "", "dx": dx, "dy": dy})
    # 补上的引脚（raw 里没有但 rel 里有）不该出现，跳过
    return pins, w, h


def pack(items, page_h, x0=None, max_conn=None):
    """满宽 shelf packing，返回 [[item...], [item...]] 按页分组。

    坐标语义：item["px"]/["py"] 是器件**中心**。
    打包时用左上角 (curx, cury) 追踪占位，最后换算成中心。
    """
    x0 = SHEET_X0 if x0 is None else x0
    pages = []
    cur = []
    curx, cury, rowh = x0, SHEET_Y0, 0
    for it in items:
        w, h = it["w"], it["h"]
        # 横向放不下 -> 换行
        if curx + w > SHEET_X1 and curx > x0:
            curx = x0
            cury += rowh + GAP_Y
            rowh = 0
        # 纵向放不下 -> 换页
        need_break = cury + h > page_h and cur
        # 连接数超限 -> 换页（标记容量约束：A4 实测 152 条导线后饱和，
        # 单页连接数控制在 60 以内才留得住标记空间）
        if max_conn is not None and cur:
            cur_conn = sum(1 for it2 in cur for q in it2["pins"] if q["net"])
            if cur_conn + it["conn"] > max_conn:
                need_break = True
        if need_break:
            pages.append(cur)
            cur = []
            curx, cury, rowh = x0, SHEET_Y0, 0
        it["px"] = snap(curx + w / 2.0)
        it["py"] = snap(cury + h / 2.0)
        cur.append(it)
        curx = snap(curx + w + GAP_X)
        rowh = max(rowh, h)
    if cur:
        pages.append(cur)
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default=None)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    if a.board:
        files = [os.path.join(SRC, a.board + ".json")]
    else:
        files = [p for p in sorted(glob.glob(os.path.join(SRC, "*.json")))
                 if not os.path.basename(p).startswith("_")
                 and os.path.getsize(p) > 0]

    page_h = SHEET_Y1
    total_pages = 0
    report = []
    for path in files:
        board = os.path.basename(path)[:-5]
        if not os.path.isfile(path):
            print("!! missing %s" % board)
            continue
        doc = json.load(open(path, encoding="utf-8"))
        mod = doc["modules"][0]
        ref2pf = netlist_parttypes(board)

        items = []
        for pl in mod["placements"]:
            ref = pl["designator"]
            pt, pf = ref2pf.get(ref, ("", ""))
            if not pf:
                pf = (pl.get("footprintRef") or {}).get("name") or ""
            npins_hint = None
            if pf == CONN_FP:
                npins_hint = 64
            pins, w, h = rebuild_pins(pl, npins_hint)
            items.append({"designator": ref, "w": w, "h": h, "pins": pins,
                          "conn": sum(1 for q in pins if q["net"])})

        # 连接器单独处理：64 脚竖排，两侧各 32 个引脚都要甩标记，
        # 必须贴最左侧（用户要求「排针放在最左侧」），且右侧留足标记空间。
        conn = [it for it in items if it["designator"].startswith("J_")]
        rest = [it for it in items if not it["designator"].startswith("J_")]
        rest.sort(key=lambda it: (-it["h"], -it["w"]))

        # 先给连接器占位：贴左侧，纵向居中。
        # 但连接器左右两列引脚都要甩标记（左列 dx≈-30、右列 dx≈+30），
        # 左列往左伸出时若贴着 x=0 会报 "label leaves the usable sheet area"。
        # 所以整体右移 MARK_ROOM，让左列有 ~100 raw 的标记空间。
        MARK_ROOM = 100
        reserved_w = 0
        for it in conn:
            it["px"] = snap(SHEET_X0 + MARK_ROOM + it["w"] / 2.0)
            it["py"] = snap((SHEET_Y0 + page_h) / 2.0)
            reserved_w = max(reserved_w, it["w"] + MARK_ROOM + GAP_X)
        # 其余器件从连接器右侧开始排
        pages = pack(rest, page_h, x0=snap(SHEET_X0 + reserved_w), max_conn=MAX_CONN)
        # 连接器挂到第 0 页（它只有一个，跨页没有意义）
        if conn and pages:
            pages[0].extend(conn)
        elif conn:
            pages = [conn]
        total_pages += len(pages)
        out = {
            "board": board,
            "sheet": {"x0": SHEET_X0, "y0": SHEET_Y0,
                      "x1": SHEET_X1, "y1": SHEET_Y1},
            "pages": [{"index": i,
                       "placements": [{"designator": it["designator"],
                                       "x": it["px"], "y": it["py"],
                                       "w": it["w"], "h": it["h"],
                                       "pins": it["pins"]}
                                      for it in pg]}
                      for i, pg in enumerate(pages)],
        }
        json.dump(out, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        maxh = max((it["h"] for it in items), default=0)
        report.append((board, len(items), len(pages), maxh))

    print("%-22s %4s %5s %7s" % ("board", "devs", "pages", "maxH"))
    for b, n, pg, mh in report:
        flag = "" if pg == 1 else "  <-- 分页"
        print("%-22s %4d %5d %7d%s" % (b, n, pg, mh, flag))
    print("\n共 %d 块板 / %d 页" % (len(report), total_pages))


if __name__ == "__main__":
    main()
