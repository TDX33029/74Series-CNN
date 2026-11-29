#!/usr/bin/env python3
"""原理图排版 v2 —— 照 user 给的 LED 模块样式。

user 在 Board6 放的 LED 模块实测（这是要复刻的标准）：
    R2037 (200,555) rot90   pin1(200,535) pin2(200,575)   +VLED 在上
    R2038 (140,595) rot90   pin1(140,575) pin2(140,615)
    LED2019 (200,605) rot270 pin A(200,585) C(200,625)
    Q2019  (160,575) rot0   C(170,595)
    GND 符号 (170,520)
  网格 20，器件中心间距 40~60，引脚天然落在同一 x/y 线上。

要点：
  1. 网格对齐到 20（EDA 的 0.01inch 网格以 10 为基本单位，器件引脚间距通常 10/20）
  2. 器件的引脚端点必须落在**同一坐标**才能靠网络标签合并——
     所以在放件时，让相邻器件的引脚 x 或 y 对齐，而不是让中心对齐
  3. 网络标签直接用原始网名（带 / 的保留），只有 B04-x::$$ 这种自动名改成 AUTO_xxx
  4. 不用 NetPort，全用 NetLabel
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# EDA 原理图网格：0.01 inch = 10 mil。器件引脚间距多为 10 或 20。
GRID = 10


def snap(v):
    return int(round(v / GRID) * GRID)


# 器件符号的引脚跨度（中心到最远引脚的距离），单位 10 mil
# 由实测得出：DIP-16 左列 pin1 在中心 x-40；LED 两脚中心 ±20
SYM = {
    "IC16":  {"half_w": 40, "pin_pitch": 10, "pins_side": 8},
    "IC14":  {"half_w": 40, "pin_pitch": 10, "pins_side": 7},
    "IC20":  {"half_w": 50, "pin_pitch": 10, "pins_side": 10},
    "IC28":  {"half_w": 60, "pin_pitch": 10, "pins_side": 14},
    "LED":   {"half_w": 0,  "pin_pitch": 40, "pins_side": 1},   # 竖放，两脚上下 40
    "R":     {"half_w": 0,  "pin_pitch": 40, "pins_side": 1},   # 竖放，两脚上下 40
    "Q":     {"half_w": 10, "pin_pitch": 10, "pins_side": 2},
}


def sym_for(cname, fp):
    if cname.startswith("AT27C") or "PDIP-28" in fp:
        return "IC28"
    if "PDIP-20" in fp or "25." in fp:
        return "IC20"
    if "DIP-14" in fp or "PDIP-14" in fp:
        return "IC14"
    if "DIP-16" in fp or "PDIP-16" in fp:
        return "IC16"
    return "IC16"


class Layout:
    """按 user 的 LED 模块为模板，把整板排成紧凑的功能块 + LED 模块阵列。"""

    def __init__(self, bd):
        self.bd = bd
        self.front = list(bd["front"])
        self.back = list(bd["back"])

    # ---------- IC 区：紧排，左输入右输出 ----------
    def ic_area(self):
        ics = [f for f in self.front if not f["ref"].startswith("LED")]
        leds = [f for f in self.front if f["ref"].startswith("LED")]

        # 同型号聚在一起，型号内按 ref 排
        ics.sort(key=lambda f: (f["cname"], f["ref"]))

        # IC 尺寸按符号跨度决定间距：宽 200（左右各 100），高 = pins_side*pitch + 40
        blocks = []
        x0, y0 = 200, 200
        col_w = 240
        row_gap = 40
        per_row = 6
        ymax = 0
        for i, f in enumerate(ics):
            r, c = divmod(i, per_row)
            s = SYM[sym_for(f["cname"], f["fp"])]
            h = s["pins_side"] * s["pin_pitch"] * 2 + 60
            x = x0 + c * col_w
            y = y0 + r * (h + row_gap)
            blocks.append({"ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                           "x": snap(x), "y": snap(y), "rot": 0, "sym": s,
                           "kind": "IC"})
            ymax = max(ymax, y)
        ic_bottom = ymax + 400
        return blocks, leds, ic_bottom

    # ---------- LED 模块：复刻 user 样式 ----------
    def led_modules(self, leds, y0):
        """每个 LED 组占一个 120x100 的小格，内部按 user 的相对位置：
             (0,0)   Q        (40,-20) Rbase
             (-20,20) Rled    (40,30)  LED
           GND 符号贴在 Q 的 E 脚下方。
        组间水平间隔 40，一行 10 组。
        """
        # 背面件按 anchor 分桶
        bucket = {}
        for b in self.back:
            a = b.get("anchor_led")
            if a:
                bucket.setdefault(a, []).append(b)

        mods = []
        CW, CH, PER = 160, 180, 10
        for i, l in enumerate(sorted(leds, key=lambda f: f["ref"])):
            r, c = divmod(i, PER)
            ox = 200 + c * CW
            oy = y0 + r * CH
            grp = bucket.get(l["ref"], [])
            rr = [b for b in grp if b["kind"] == "R"]
            qq = [b for b in grp if b["kind"] == "Q"]
            items = []
            # LED 竖放在右
            items.append({"ref": l["ref"], "cname": l["cname"], "fp": l["fp"],
                          "x": snap(ox + 80), "y": snap(oy + 60), "rot": 270,
                          "kind": "LED"})
            # Q 在 LED 左侧
            if qq:
                items.append({"ref": qq[0]["ref"], "cname": qq[0]["cname"],
                              "fp": qq[0]["fp"], "x": snap(ox + 40), "y": snap(oy + 40),
                              "rot": 0, "kind": "Q"})
            # 两个 R 竖放，一上一下
            for k, rb in enumerate(rr[:2]):
                items.append({"ref": rb["ref"], "cname": rb["cname"],
                              "fp": rb["fp"], "x": snap(ox + 80 - k * 40),
                              "y": snap(oy + (20 if k == 0 else 100)),
                              "rot": 90, "kind": "R"})
            mods.append({"anchor": l["ref"], "ox": ox, "oy": oy, "items": items})

        # 无 anchor 的散件（原 LED 组数据里没有归属的 R/Q）也必须放上去，
        # 否则它们的引脚没有网络标签，网表会对不上。
        orphans = [b for b in self.back if not b.get("anchor_led")]
        if orphans:
            oy2 = y0 + math.ceil(max(1, len(leds)) / PER) * CH + 40
            for j, o in enumerate(sorted(orphans, key=lambda z: z["ref"])):
                r2, c2 = divmod(j, PER)
                mods.append({"anchor": None,
                             "ox": 200 + c2 * CW,
                             "oy": oy2 + r2 * 100,
                             "items": [{"ref": o["ref"], "cname": o["cname"],
                                        "fp": o["fp"],
                                        "x": snap(200 + c2 * CW + 40),
                                        "y": snap(oy2 + r2 * 100 + 40),
                                        "rot": 90 if o["kind"] == "R" else 0,
                                        "kind": o["kind"]}]})
        return mods


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    a = ap.parse_args()

    build = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_build.json"),
                           encoding="utf-8"))
    bd = build["boards"][a.board - 1]
    L = Layout(bd)
    ics, leds, bottom = L.ic_area()
    mods = L.led_modules(leds, bottom)

    print("=" * 84)
    print("排版 v2  板 %d（复刻 user 的 LED 模块样式）" % a.board)
    print("=" * 84)
    print("  IC %d 个  LED 模块 %d 个" % (len(ics), len(mods)))
    if ics:
        print("  IC 区: x %d..%d  y %d..%d"
              % (min(b["x"] for b in ics), max(b["x"] for b in ics),
                 min(b["y"] for b in ics), max(b["y"] for b in ics)))
    if mods:
        print("  LED 区: y %d..%d" % (mods[0]["oy"], mods[-1]["oy"]))

    # 输出展开后的逐个器件坐标
    parts = list(ics)
    for m in mods:
        parts.extend(m["items"])
    out = os.path.join(ROOT, ".work", "auth", "layout_b%d.json" % a.board)
    json.dump({"board": a.board, "parts": parts,
               "modules": [{"anchor": m["anchor"], "ox": m["ox"], "oy": m["oy"]}
                           for m in mods]},
              open(out, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print()
    for p in parts[:14]:
        print("   %-10s %-22s (%5d,%5d) rot=%d"
              % (p["ref"], p["cname"][:22], p["x"], p["y"], p["rot"]))
    print("   ... 共 %d 件" % len(parts))
    print()
    print("-> %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
