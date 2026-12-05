#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成每板连接器的引脚分配表（按书页几何模型）。

物理模型（用户 2026-12-05 定稿，唯一口径）：
  一片纸 = 一块板：正面 = 第(2N-1)面，反面 = 第(2N)面。
  第1叶在最上面，第2叶在下面，**第2面贴着第3面**；胶装去掉，一叶一叶摞起来，
  四边对齐 ⇒ 贴着的两张纸，同一个位置的焊盘必须是同一个网
  （不镜像、不旋转、不偏移）。

由此：
  每道接缝只占一个面 —— 板N 的反面(L2) 接 板N+1 的正面(L1)。
  板N 的正面(L1) 承载与板N-1 的接缝；首板只有反面、末板只有正面。
  一个面上的两个连接器：靠胶装端在前、靠外侧端在后，前 50 个网进靠胶装端。

本文件已彻底替换 2026-11 的旧实现（旧版把接缝网按网名排序切成两半，塞给
「同一条边的两个连接器」，完全不看几何，导致全批接缝网落在碰不到的位置）。

真正的分配逻辑只有一份：reconcile/render_group.py 的 build_connmap /
assign_face / pin_order / conn_faces。本脚本只做导出，避免两处逻辑分叉。

输出 .work/auth/<组>_connmap_bN.json（旧文件改名 .bak_edgegroup_20261205）。

usage: conn_pinmap.py --group B05A_POOL1
       conn_pinmap.py --groups B05A_POOL1,B07A_POOL2
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_group as R          # noqa: E402


def gen(group):
    build = R.load(os.path.join(R.AUTH, group + "_build.json"))
    alias = R.build_alias(build)
    out = {}
    for bd in build["boards"]:
        bno = bd["board"]
        cm = R.build_connmap(bd, alias, R.conn_faces(group, bno))
        path = os.path.join(R.AUTH, "%s_connmap_b%d.json" % (group, bno))
        bak = path + ".bak_edgegroup_20261205"
        if os.path.exists(path) and not os.path.exists(bak):
            os.rename(path, bak)
        json.dump(cm, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        out[bno] = cm
        print("  板%d  正面(L1) %2d 网 -> %-12s  反面(L2) %2d 网 -> %s"
              % (bno, cm["n1"], "+".join(cm["f1"]) or "无",
                 cm["n2"], "+".join(cm["f2"]) or "无"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--groups", default="")
    a = ap.parse_args()
    groups = [g.strip() for g in (a.groups or a.group).split(",") if g.strip()]
    if not groups:
        raise SystemExit("需要 --group 或 --groups")
    for g in groups:
        print("== %s" % g)
        gen(g)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
