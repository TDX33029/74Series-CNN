#!/usr/bin/env python3
"""原理图排版：按功能分块，信号左→右，不是坐标网格。

布局规则（吸取上次"把原理图排成 PCB"的教训）：
  1. 每个 IC 一个「功能块」，块内垂直排列相邻的引脚对
  2. 功能块从左到右排列，同一行最多 BLOCK_PER_ROW 个，超了换行
  3. 输入引脚在符号左侧、输出在右侧 —— 网络标签贴在引脚外侧
     （通过 getAllPins 拿真实引脚坐标，再向外偏移）
  4. 电源用 createNetFlag（Power/Ground），信号用 createNetLabel
  5. 跨板网单独用 PORT 标签，集中在图框边缘，一眼能看出接缝内容

坐标单位：0.01 inch = 10 mil。符号宽约 400（4 inch），块间距 240。

输出 .work/auth/sch_plan_b{N}.json：
  blocks[i] = {ref, cname, lib, dev, x, y, pins:[{num,x,y,side}]}
  labels[]  = {net, x, y, kind: 'signal'|'power'|'port'}
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, ".work", "auth", "B04_build.json")
PLACE = os.path.join(ROOT, ".work", "auth", "place_ident.json")

# 原理图版面（单位 0.01 inch）
BLOCK_W = 520          # 单块占宽
BLOCK_H = 300          # 单块占高
GAP_X = 120
GAP_Y = 180
PER_ROW = 5
ORIGIN_X = 200
ORIGIN_Y = 200
PAGE_W = 4600
PAGE_H = 3600

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def pwr_kind(nm):
    if nm in ("GND", "AGND", "DGND") or nm.endswith("::GND"):
        return "Ground"
    return "Power"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    a = ap.parse_args()

    build = json.load(open(BUILD, encoding="utf-8"))
    place = json.load(open(PLACE, encoding="utf-8"))
    bd = build["boards"][a.board - 1]

    out("=" * 88)
    out("原理图排版  板 %d" % a.board)
    out("=" * 88)
    out("  正面 %d  背面 %d  内部网 %d  上接缝 %d  下接缝 %d"
        % (len(bd["front"]), len(bd["back"]), len(bd["nets"]),
           len(bd["seam_up"]), len(bd["seam_dn"])))

    # ---- 功能块排序：按器件类型聚拢，同类型相邻 ----
    order = {"AT27C512R-70PU": 0, "SN74HC157N": 1, "CD74HCT574EE4": 2,
             "SN74HCT273N": 3, "SN74HC86N": 4}
    front = sorted(bd["front"], key=lambda f: (order.get(f["cname"], 9), f["ref"]))

    blocks = []
    for i, f in enumerate(front):
        r, c = divmod(i, PER_ROW)
        x = ORIGIN_X + c * (BLOCK_W + GAP_X)
        y = ORIGIN_Y + r * (BLOCK_H + GAP_Y)
        pi = place.get("%s|%s" % (f["cname"], f["fp"])) or {}
        blocks.append({
            "ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
            "lib": pi.get("lib") or f.get("lib"),
            "dev": pi.get("uuid") or f.get("lib_uuid"),
            "x": x, "y": y, "row": r, "col": c,
        })

    nrow = math.ceil(len(blocks) / PER_ROW)
    out("  功能块 %d 个，%d 行 x %d 列" % (len(blocks), nrow, PER_ROW))

    # ---- 网络归类 ----
    nets = bd["nets"]
    seam = set(bd["seam_up"]) | set(bd["seam_dn"])
    internal = {k: v for k, v in nets.items() if k not in seam}

    out("  内部网 %d   接缝网 %d" % (len(internal), len(seam)))

    # 尊短路检查：单点网（只连一个器件的一个脚）没有意义，但要保留
    single = sum(1 for v in nets.values() if len(v) == 1)
    out("  单点网 %d（保留，接测试点/未用脚）" % single)

    plan = {
        "board": a.board,
        "page": {"w": PAGE_W, "h": PAGE_H},
        "blocks": blocks,
        "nets": {k: v for k, v in nets.items()},
        "seam": sorted(seam),
        "seam_up": bd["seam_up"], "seam_dn": bd["seam_dn"],
        "nrow": nrow,
    }
    p = os.path.join(ROOT, ".work", "auth", "sch_plan_b%d.json" % a.board)
    json.dump(plan, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    for b in blocks:
        out("    %-8s %-16s @ (%4d,%4d)  dev=%s"
            % (b["ref"], b["cname"], b["x"], b["y"], (b["dev"] or "?")[:12]))
    out("")
    out("-> %s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
