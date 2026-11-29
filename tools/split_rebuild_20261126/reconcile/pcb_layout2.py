#!/usr/bin/env python3
"""B04 PCB 布局 —— 天际线（skyline）装箱，比货架装箱密得多。

为什么需要这个：
  板面填充率 57%~87%。货架装箱在这种密度下只能做到 60~70%，
  8/9 块板行高溢出。天际线算法可以在同一板面上塞进去。

算法：
  1. 板面是一张 (avail_w x avail_h) 的矩形，维护「天际线」= 每列当前高度
  2. 每个器件（可横放/竖放）尝试放到天际线最低的位置，选「浪费最少」的
  3. 放不下就试另一种朝向
  4. 全部放完检查最高点是否 <= avail_h

这是经典的 Bottom-Left Skyline，对混合尺寸矩形效果远好于货架。

用法：
  python -I reconcile/pcb_layout2.py --all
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
GAP = 24           # 器件间距，比货架的 40 小，天际线能处理
BIG_ITEM = 600     # 边长超过这个算大件，先放它定骨架


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


class Skyline:
    """天际线装箱器。坐标原点左上，(0,0) 是第一行顶部。"""

    def __init__(self, w, h):
        self.W = w
        self.H = h
        self.sky = [(0, 0, w)]   # [(x_start, y_top, width)]

    def _height_at(self, x, width):
        """区间 [x, x+width) 上的最大高度，以及是否落在同一段内。"""
        for sx, sy, sw in self.sky:
            if sx <= x and x + width <= sx + sw:
                return sy
        return None

    def _place(self, x, width, height):
        """在 x 处放下 width x height，更新天际线。返回 y_top。"""
        y = self._height_at(x, width)
        if y is None:
            return None
        new = []
        for sx, sy, sw in self.sky:
            se = sx + sw
            if se <= x or sx >= x + width:
                new.append((sx, sy, sw))
                continue
            if sx < x:
                new.append((sx, sy, x - sx))
            if se > x + width:
                new.append((x + width, sy, se - (x + width)))
        new.append((x, y + height, width))
        new.sort()
        # 合并同高度相邻段
        merged = []
        for seg in new:
            if merged:
                px, py, pw = merged[-1]
                if py == seg[1] and px + pw == seg[0]:
                    merged[-1] = (px, py, pw + seg[2])
                    continue
            merged.append(seg)
        self.sky = merged
        return y

    def try_place(self, width, height):
        """找最好的落点。返回 (x, y_top) 或 None。"""
        best = None
        candidates = sorted({sx for sx, sy, sw in self.sky})
        for x in candidates:
            if x + width > self.W:
                continue
            y = self._height_at(x, width)
            if y is None or y + height > self.H:
                continue
            # 评分：新顶面越低越好（bottom-left），其次左越好
            score = (y + height, x)
            if best is None or score < best[0]:
                best = (score, x, y)
        if best is None:
            return None
        _, x, y = best
        self._place(x, width, height)
        return (x, y)

    def max_h(self):
        return max(sy for sx, sy, sw in self.sky)


def pack(items, avail_w, avail_h, allow_rotate, order="area"):
    """尝试装箱。返回 (parts_or_None, max_h, failed_ref)。

    两阶段：
      1. 大件（宽或高 >= BIG_ITEM）先用天际线放，它们决定行骨架
      2. 小件再用天际线填缝
    单阶段天际线在 85% 填充率下会让最后几个大件无处可去；
    先放大件能把骨架钉稳，小件自然流进剩余孔洞。
    """
    def _run(seq):
        sk = Skyline(avail_w, avail_h)
        out = []
        for it in seq:
            opts = [(it["w0"], it["h0"], 0)]
            if allow_rotate and (it["w9"], it["h9"]) != (it["w0"], it["h0"]):
                opts.append((it["w9"], it["h9"], 90))
            placed = False
            for (w, h, rot) in sorted(opts, key=lambda z: (-z[0], z[1])):
                r = sk.try_place(w + GAP, h + GAP)
                if r:
                    x, y = r
                    out.append({"ref": it["ref"], "kind": it["kind"],
                                "fp": it["fp"], "x": int(x + w // 2),
                                "y": int(y + h // 2), "w": w, "h": h,
                                "rot": rot})
                    placed = True
                    break
            if not placed:
                return None, sk.max_h(), it["ref"]
        return out, sk.max_h(), None

    def key_fn(z):
        if order == "area":
            return -z["w0"] * z["h0"]
        if order == "w":
            return -max(z["w0"], z["h0"])
        return -z["h0"]

    big = [z for z in items if max(z["w0"], z["h0"]) >= BIG_ITEM]
    small = [z for z in items if max(z["w0"], z["h0"]) < BIG_ITEM]
    big.sort(key=lambda z: (key_fn(z), z["ref"]))
    small.sort(key=lambda z: (key_fn(z), z["ref"]))

    # 两阶段：大件骨架 -> 小件填缝。失败则回退单阶段。
    out1, h1, f1 = _run(big + small)
    if out1 is not None:
        return out1, h1, None
    out2, h2, f2 = _run(sorted(items, key=lambda z: (key_fn(z), z["ref"])))
    if out2 is not None:
        return out2, h2, None
    return None, max(h1, h2), f1 or f2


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
    log("板面 %dx%d，器件区 %dx%d（上下各留 %d 给连接器）"
        % (BOARD_W, BOARD_H, avail_w, avail_h, CONN_ZONE))
    log("")

    bad = []
    for bno in bnos:
        bd = build["boards"][bno - 1]
        base = []
        for x in bd["front"] + bd["back"]:
            g = geom.get(x["fp"], {})
            w0 = int(math.ceil(g.get("w0", 300)))
            h0 = int(math.ceil(g.get("h0", 150)))
            base.append({"ref": x["ref"], "kind": x["kind"], "fp": x["fp"],
                         "w0": w0, "h0": h0,
                         "w9": int(math.ceil(g.get("w90", h0))),
                         "h9": int(math.ceil(g.get("h90", w0)))})

        res = None
        best = None
        for order in ("area", "w", "h"):
            for rot in (True, False):
                r2, hh2, failed = pack(base, avail_w, avail_h,
                                       allow_rotate=rot, order=order)
                if r2 is not None:
                    if best is None or hh2 < best[1]:
                        best = (r2, hh2, order, rot)
                elif best is None:
                    best = (None, hh2, order, rot, failed)
        if best and best[0] is not None:
            res, hh, order, rot = best
            ok = True
        else:
            res, hh = None, (best[1] if best else 0)
            ok = False
            order = best[2] if best else "?"
            failed = best[4] if best and len(best) > 4 else "?"
        area = sum(z["w0"] * z["h0"] for z in base)
        log("板%-2d 器件 %-3d 面积 %6.2fM/%6.2fM (%4.1f%%)  最高点 %4d/%-4d  策略%-5s %s"
            % (bno, len(base), area / 1e6, avail_w * avail_h / 1e6,
               100.0 * area / (avail_w * avail_h), hh, avail_h,
               order if ok else "%s" % order,
               "OK" if ok else "!! 装不下（卡在 %s）" % failed))

        if not ok:
            bad.append(bno)
            continue

        # 天际线坐标是「从顶部往下」，转成 PCB（y 向上）
        out = []
        for p in res:
            out.append({"ref": p["ref"], "kind": p["kind"], "fp": p["fp"],
                        "x": p["x"] + EDGE,
                        "y": BOARD_H - CONN_ZONE - p["y"],
                        "w": p["w"], "h": p["h"], "rot": p["rot"]})
        path = os.path.join(AUTH, "pcb_b%d.json" % bno)
        json.dump({"board": bno, "parts": out, "max_h": hh,
                   "avail": [avail_w, avail_h], "algo": "skyline"},
                  open(path, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)

    log("")
    log("合计 %d 板，%d 板装不下%s"
        % (len(bnos), len(bad), "" if not bad else ": %s" % bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
