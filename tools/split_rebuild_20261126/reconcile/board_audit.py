#!/usr/bin/env python3
"""对全部原始 PCB 做一次权威体检：板框尺寸、真实铜层、电源铜箔、焊盘。

要回答的问题（直接对应"供电和地回路在高密度布线里能活下来吗"）：
  1. 原始板到底多大？板框在哪一层、多少 mm？
  2. 名义 6 层，实际有几层走了线？内层是否全是空的？
  3. GND / +5V / +VLED 在原始板上有多少真实铜箔（LINE + VIA）？
     —— 如果为 0，说明原始板从未布过电源，所谓"已布通"根本不成立。
  4. 每块板焊盘总数、器件数。

数据全部来自 .epru 原始记录，不依赖 EDA 连接器。

用法：
  python -I reconcile/board_audit.py --raw ../BACKUP_74CNN_20261128/epru/raw
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')

PWR = {"GND", "AGND", "DGND", "+5V", "+VLED", "VCC", "VDD", "+3V3"}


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


def base(n):
    return (n or "").rsplit("/", 1)[-1].upper()


def is_pwr(n):
    return base(n) in PWR


def audit(path):
    layers = {}
    cu_layers = set()
    outline = None
    line_layers = collections.Counter()
    pwr_len = collections.Counter()
    pwr_via = collections.Counter()
    pwr_lines = collections.Counter()
    sig_len = 0.0
    sig_lines = 0
    sig_vias = 0
    pads = 0
    pad_keys = set()
    by_e = collections.Counter()
    comps = set()
    xs = []
    ys = []

    for t, hd, tail in recs(path):
        if t == "LAYER":
            try:
                a = json.loads(hd["id"])
                d = json.loads(tail)
                layers[a[1]] = (d.get("layerType"), d.get("layerName"),
                                d.get("use"))
            except Exception:
                pass
        elif t == "LAYER_PHYS":
            try:
                a = json.loads(hd["id"])
                cu_layers.add(a[1])
            except Exception:
                pass
        elif t == "POLY":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            if d.get("layerId") == 11:      # OUTLINE
                p = d.get("path") or []
                # path: ["R", x0,y0, x1,y1, r]
                if len(p) >= 5 and p[0] == "R":
                    x0, y0, x1, y1 = p[1], p[2], p[3], p[4]
                    outline = (abs(x1 - x0) / 100.0, abs(y1 - y0) / 100.0)
        elif t == "LINE":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            nm = d.get("netName") or ""
            x0, y0 = d.get("startX", 0), d.get("startY", 0)
            x1, y1 = d.get("endX", 0), d.get("endY", 0)
            L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            line_layers[d.get("layerId")] += 1
            xs += [x0, x1]
            ys += [y0, y1]
            if is_pwr(nm):
                pwr_len[nm] += L
                pwr_lines[nm] += 1
            else:
                sig_len += L
                sig_lines += 1
        elif t == "VIA":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            nm = d.get("netName") or ""
            if is_pwr(nm):
                pwr_via[nm] += 1
            else:
                sig_vias += 1
        elif t == "PAD_NET":
            try:
                a = json.loads(hd.get("id") or "")
            except Exception:
                continue
            if isinstance(a, list) and len(a) >= 4:
                pad_keys.add((a[1], str(a[2])))
                pads += 1
                by_e[a[3]] += 1
        elif t == "COMPONENT":
            if hd.get("id"):
                comps.add(hd["id"])

    used_cu = sorted(k for k, v in layers.items()
                     if v[0] in ("TOP", "BOTTOM", "SIGNAL") and v[2])
    return {
        "devs": len(comps),
        "pads": pads,
        "pads_unique": len(pad_keys),
        "outline_mm": outline,
        "bbox_mm": (round((max(xs) - min(xs)) / 100.0, 2),
                    round((max(ys) - min(ys)) / 100.0, 2)) if xs else None,
        "cu_layers_decl": sorted(cu_layers),
        "cu_used": used_cu,
        "line_layers": {str(k): v for k, v in sorted(
            line_layers.items(), key=lambda kv: -kv[1])},
        "sig_lines": sig_lines,
        "sig_len_mm": round(sig_len / 100.0, 1),
        "sig_vias": sig_vias,
        "pwr_lines": dict(pwr_lines),
        "pwr_len_mm": {k: round(v / 100.0, 1) for k, v in pwr_len.items()},
        "pwr_vias": dict(pwr_via),
        "pwr_total_lines": sum(pwr_lines.values()),
        "pwr_total_len_mm": round(sum(pwr_len.values()) / 100.0, 1),
        "pad_by_e_top": by_e.most_common(6),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()

    res = {}
    for f in sorted(glob.glob(os.path.join(a.raw, "*.epru"))):
        head = open(f, encoding="utf-8", errors="replace").read(400)
        if '"docType":"PCB"' not in head:
            continue
        uuid = os.path.basename(f)[:-5]
        r = audit(f)
        if not r["pads"]:
            continue
        res[uuid] = r

    out("%-18s %5s %5s %9s %7s %6s %8s  %s"
        % ("pcb", "devs", "pads", "sigLen_mm", "sigLin", "sigVia",
           "pwrLen_mm", "outline"))
    n_nopwr = 0
    for uuid, r in sorted(res.items(), key=lambda kv: -kv[1]["sig_len_mm"]):
        if r["pwr_total_len_mm"] == 0:
            n_nopwr += 1
        ol = r["outline_mm"]
        out("%-18s %5d %5d %9.0f %7d %6d %8.1f  %s"
            % (uuid, r["devs"], r["pads"], r["sig_len_mm"], r["sig_lines"],
               r["sig_vias"], r["pwr_total_len_mm"],
               ("%.2f x %.2f mm" % ol) if ol else "无板框"))

    out("\n=== 汇总 ===")
    out("板数 %d，其中电源铜箔为 0 的 %d 块" % (len(res), n_nopwr))
    tot_pwr = sum(r["pwr_total_len_mm"] for r in res.values())
    tot_sig = sum(r["sig_len_mm"] for r in res.values())
    out("信号铜箔合计 %.0f mm，电源铜箔合计 %.0f mm" % (tot_sig, tot_pwr))

    out("\n=== 用到的铜层（全部板） ===")
    cc = collections.Counter()
    for r in res.values():
        for L, n in r["line_layers"].items():
            cc[L] += n
    for L, n in sorted(cc.items(), key=lambda kv: int(kv[0])):
        out("  layer %-3s : %8d 条线段" % (L, n))

    out("\n=== 板框尺寸分布 ===")
    oc = collections.Counter()
    for r in res.values():
        ol = r["outline_mm"]
        oc[("%.2f x %.2f" % ol) if ol else "无"] += 1
    for k, v in oc.most_common():
        out("  %-22s %d 块" % (k, v))

    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s" % a.json)


if __name__ == "__main__":
    main()
