#!/usr/bin/env python3
"""从 pcb dump 提取一块板的完整可计算模型（器件几何 + 网表 + 封装分类）。

这个脚本只读 dump JSON，不碰 EDA，因此可以反复运行、快速迭代。

输出结构：
  devs: [{des, dev, layer, x, y, rot, kind, side, fp_w, fp_h, pins:{pin:[x,y]}}]
  nets: {net: [[des,pin], ...]}
  统计: 每类器件数量、正面占用面积、焊盘总数

用法：
  python -I reconcile/extract_model.py --dump .work/B04-2_verified.json \
         --out .work/B04-2_model.json
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


# 器件类型判定：靠位号前缀 + device 名
def classify(des, dev):
    d = (dev or "").upper()
    p = re.match(r"^([A-Za-z]+)", des or "")
    pre = (p.group(1) if p else "").upper()
    if pre == "J":
        return "header"
    if pre.startswith("LED"):
        return "led"
    if pre == "Q":
        return "sot23"
    if pre in ("R", "RP"):
        return "chip2"
    if pre == "U":
        if "DIP-28" in d or "PDIP-28" in d:
            return "dip28"
        if "DIP-20" in d or "PDIP-20" in d:
            return "dip20"
        if "DIP-16" in d:
            return "dip16"
        if "DIP-14" in d or "PDIP-14" in d:
            return "dip14"
        return "ic_other"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    d = json.load(open(a.dump, encoding="utf-8"))
    comps = d["components"]

    devs = []
    nets = collections.defaultdict(list)
    kinds = collections.Counter()

    for c in comps:
        des = c.get("designator")
        dev = c.get("device")
        k = classify(des, dev)
        kinds[k] += 1
        pins = {}
        for p in (c.get("pads") or []):
            pn = str(p.get("padNumber"))
            pins[pn] = [p.get("x"), p.get("y")]
            nm = p.get("net")
            if nm:
                nets[nm].append([des, pn])
        bb = c.get("bbox") or {}
        devs.append({
            "des": des,
            "dev": dev,
            "layer": c.get("layer"),
            "x": c.get("x"),
            "y": c.get("y"),
            "rot": c.get("rotation"),
            "kind": k,
            "pid": c.get("primitiveId"),
            "bbox": bb,
            "w": (bb.get("maxX", 0) - bb.get("minX", 0)) if bb else None,
            "h": (bb.get("maxY", 0) - bb.get("minY", 0)) if bb else None,
            "pins": pins,
            "npin": len(pins),
        })

    multi = {k: v for k, v in nets.items() if len(v) >= 2}

    pt = d["outline"]["points"]
    xs = [p[0] for p in pt]
    ys = [p[1] for p in pt]
    board = {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys)}

    res = {
        "board": board,
        "board_w": board["x1"] - board["x0"],
        "board_h": board["y1"] - board["y0"],
        "copperLayers": d.get("copperLayers"),
        "devs": devs,
        "nets": multi,
        "nets_all": len(nets),
        "nets_multi": len(multi),
        "kinds": dict(kinds),
        "rules": d.get("rules"),
    }
    json.dump(res, open(a.out, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)

    out("板框 %.1f x %.1f mil   铜层 %s" % (res["board_w"], res["board_h"],
                                            res["copperLayers"]))
    out("器件 %d  网络 %d(多脚 %d)" % (len(devs), res["nets_all"],
                                       res["nets_multi"]))
    out("类型: %s" % json.dumps(dict(kinds), ensure_ascii=False))
    out("")
    out("%-6s %-12s %-22s %6s %6s %5s %4s" %
        ("kind", "des", "dev", "w", "h", "pins", "layer"))
    for v in sorted(devs, key=lambda z: (z["kind"], z["des"])):
        out("%-6s %-12s %-22s %6s %6s %5d %4s"
            % (v["kind"], v["des"], (v["dev"] or "")[:22],
               ("%.0f" % v["w"]) if v["w"] else "-",
               ("%.0f" % v["h"]) if v["h"] else "-",
               v["npin"], v["layer"]))
    out("\n-> %s" % a.out)


if __name__ == "__main__":
    main()
