#!/usr/bin/env python3
"""宽度感知成行装箱器 + 容量标定。

next-fit 按线性序切行只填到 79%，因为不同宽度的器件混在一行会留大空隙。
本脚本改为：把器件按高度分档，同一档内按宽度做 best-fit 装行，
让每行宽度逼近 3877。先标定单板真实可达容量，再决定板数。
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")

MM = 39.3701
W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
EDGE = 30.0
CONN_Y = 402.25
UW = W_MIL - 2 * EDGE
UH = H_MIL - 2 * CONN_Y
CAP = UW * UH
GAP = 16.0


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def rows_greedy(items, uw):
    """items: [(u,w,h)]。按高度降序，每行用 best-fit 填宽。返回 rows=[(h,[u...],used_w)]"""
    order = sorted(items, key=lambda z: (-z[2], -z[1], z[0]))
    rows = []
    for u, w, h in order:
        best, bw = None, None
        for r in rows:
            if r["h"] < h - 1e-9:
                continue          # 行高必须容纳
            if r["w"] + w > uw + 1e-9:
                continue
            sub = uw - (r["w"] + w)
            if bw is None or sub < bw:
                best, bw = r, sub
        if best is None:
            rows.append({"h": h, "w": w, "u": [u]})
        else:
            best["u"].append(u)
            best["w"] += w
    return rows


def pack(items, uw, uh):
    rows = rows_greedy(items, uw)
    rows.sort(key=lambda r: -r["h"])
    tot = sum(r["h"] for r in rows)
    if tot > uh + 1e-9:
        return False, rows, tot, 0.0
    a = sum(items_width * items_height for _, items_width, items_height in
            [(u, w, h) for u, w, h in items])
    return True, rows, tot, a


def place(rows, uw):
    pl, y = [], 0.0
    for r in rows:
        x = 0.0
        for u, w, h in r["items"] if "items" in r else []:
            pass
    return pl


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    dev = m["devices"]

    items = []
    for d in dev:
        if d["kind"] not in ("IC", "LED"):
            continue
        gg = g.get(d["fp"])
        if not gg:
            continue
        items.append((d["ref"], gg["w0"] + GAP, gg["h0"] + GAP, d["kind"]))

    out("=" * 96)
    out("单板容量标定   净空 %.0f x %.0f = %.3fM mil2" % (UW, UH, CAP / 1e6))
    out("=" * 96)
    tot = sum(w * h for _, w, h, _ in items)
    out("  正面器件 %d 件   面积 %.3fM   面积下界 %.2f 板"
        % (len(items), tot / 1e6, tot / CAP))

    ok, rows, tot_h, area = pack([(r, w, h) for r, w, h, _ in items], UW, UH)
    out("")
    out("  全部器件一次成行：%d 行  总高 %.0f  需 %.2f 板" % (len(rows), tot_h, tot_h / UH))
    hh = collections.Counter(round(r["h"]) for r in rows)
    out("  行高分布: %s" % dict(sorted(hh.items())))
    util = [r["w"] / UW for r in rows]
    out("  行宽利用率: min %.1f%%  avg %.1f%%  max %.1f%%"
        % (100 * min(util), 100 * sum(util) / len(util), 100 * max(util)))

    # 逐板装满测试：贪心装到装不下为止
    pool = list(items)
    boards = []
    while pool:
        cur, rest = [], []
        # 先按面积降序依次尝试加入
        for it in sorted(pool, key=lambda z: -z[1] * z[2]):
            trial = cur + [it]
            ok, rows2, th, _ = pack([(a, b, c) for a, b, c, _ in trial], UW, UH)
            if ok:
                cur = trial
        ids = {id(x) for x in cur}
        rest = [x for x in pool if id(x) not in ids]
        if not rest and not cur:
            break
        ok, rows2, th, _ = pack([(a, b, c) for a, b, c, _ in cur], UW, UH)
        a = sum(w * h for _, w, h, _ in cur)
        boards.append((a, th, len(cur)))
        pool = rest
        if len(boards) > 20:
            break

    out("")
    out("  贪心逐板装满：%d 板" % len(boards))
    for i, (a, th, n) in enumerate(boards):
        out("    板%2d  %3d 件  %.3fM (%.1f%%)  行高 %.0f (%.1f%%)"
            % (i + 1, n, a / 1e6, 100 * a / CAP, th, 100 * th / UH))
    return 0


if __name__ == "__main__":
    sys.exit(main())
