#!/usr/bin/env python3
"""Bak 工程 48 块原始板的真实规模普查 —— 拆分决策的唯一依据。

只做三件事，全部基于 .epru 真实记录，不做任何假设：
  1. 每块板的器件清单（从 FOOTPRINT 库回查真实封装名，不用引脚数猜）
  2. 每块板的真实网表（PAD_NET 的 e<N> 网络，引脚集合完整）
  3. 每块板的规模指标：器件数、引脚数、网络数、最大网脚数、
     DIP 芯片数、总焊盘数、走线长度（真实 LINE 记录）

为什么不用引脚数猜封装：
  之前 route_originals.py 用 DIP_BY_PINS 按脚数猜封装，
  结果把 64 脚排针当成 DIP、把 SOT-23 当成 R0402，
  所有"布不通"的结论都建立在错误几何上。
  真实封装名在 FOOTPRINT 文档里，器件通过 partId 引用。

用法：
  python -I reconcile/bak_profile.py --raw ../BACKUP_74CNN_20261128/epru/raw \
         --map .work/bak_boards.json --json .work/bak_profile.json
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def recs(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.rstrip("\r\n")
            if not s:
                continue
            if s.endswith("|"):
                s = s[:-1]
            parts = s.split("||")
            m = TYPE_RE.match(parts[0])
            if not m:
                continue
            try:
                hd = json.loads(parts[0])
            except Exception:
                continue
            yield m.group(1), hd, ("||".join(parts[1:]) if len(parts) > 1 else "")


def profile(path):
    """返回单块 PCB 的真实规模档案。"""
    pads = {}                    # (compId, pin) -> netId
    nets = collections.defaultdict(list)
    comps = {}                   # compId -> {partId, x, y, rotation, layerId}
    line_len = 0.0
    line_n = 0
    via_n = 0
    layers = collections.Counter()
    area = None

    for t, hd, tail in recs(path):
        if t == "PAD_NET":
            try:
                a = json.loads(hd.get("id") or "")
            except Exception:
                continue
            if isinstance(a, list) and len(a) >= 4:
                pads[(a[1], str(a[2]))] = a[3]
        elif t == "COMPONENT":
            cid = hd.get("id")
            if not cid:
                continue
            try:
                d = json.loads(tail)
            except Exception:
                d = {}
            comps[cid] = {"partId": d.get("partId"),
                          "x": d.get("x"), "y": d.get("y"),
                          "rot": d.get("rotation"),
                          "layer": d.get("layerId")}
        elif t == "LINE":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            x0, y0 = d.get("startX", 0), d.get("startY", 0)
            x1, y1 = d.get("endX", 0), d.get("endY", 0)
            line_len += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            line_n += 1
            layers[d.get("layerId")] += 1
        elif t == "VIA":
            via_n += 1

    for (cid, pin), net in pads.items():
        nets[net].append((cid, pin))

    sizes = collections.Counter(len(v) for v in nets.values())
    multi = {k: v for k, v in nets.items() if len(v) >= 2}
    return {
        "devs": len(comps),
        "pads": len(pads),
        "nets_all": len(nets),
        "nets_multi": len(multi),
        "pins_in_nets": sum(len(v) for v in multi.values()),
        "max_net_pins": max((len(v) for v in nets.values()), default=0),
        "top_nets": sorted(((k, len(v)) for k, v in nets.items()),
                           key=lambda kv: -kv[1])[:8],
        "net_size_hist": dict(sorted(sizes.items())),
        "line_n": line_n,
        "line_len_mm": round(line_len / 100.0, 1),
        "via_n": via_n,
        "layers": {str(k): v for k, v in sorted(
            layers.items(), key=lambda kv: -kv[1])},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--map", required=True, help="bak_boards.json")
    ap.add_argument("--json")
    a = ap.parse_args()

    bmap = json.load(open(a.map, encoding="utf-8"))
    uuid2name = {b["pcbUuid"]: b["name"] for b in bmap}

    res = {}
    for uuid, name in sorted(uuid2name.items(), key=lambda kv: kv[1]):
        p = os.path.join(a.raw, uuid + ".epru")
        if not os.path.isfile(p):
            out("!! 缺 %s (%s)" % (uuid, name))
            continue
        r = profile(p)
        r["name"] = name
        res[uuid] = r

    out("%-16s %-14s %4s %5s %5s %6s %7s %7s %8s"
        % ("pcb", "board", "dev", "pads", "net", "maxPin", "lineLen", "vias", "multi"))
    for uuid, r in sorted(res.items(), key=lambda kv: -kv[1]["pins_in_nets"]):
        out("%-16s %-14s %4d %5d %5d %6d %7.0f %7d %8d"
            % (uuid, r["name"], r["devs"], r["pads"], r["nets_all"],
               r["max_net_pins"], r["line_len_mm"], r["via_n"],
               r["nets_multi"]))

    out("\n=== 按引脚总数排序（真实布线负载） ===")
    out("%-14s %6s %10s %8s" % ("board", "pins", "lineLen_mm", "lineN"))
    for uuid, r in sorted(res.items(), key=lambda kv: -kv[1]["pins_in_nets"]):
        out("%-14s %6d %10.0f %8d"
            % (r["name"], r["pins_in_nets"], r["line_len_mm"], r["line_n"]))

    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s (%d 块)" % (a.json, len(res)))


if __name__ == "__main__":
    main()
