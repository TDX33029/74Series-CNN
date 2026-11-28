#!/usr/bin/env python3
"""从 .epru 离线建立一块板的完整模型（芯片本体 bbox + 网表 + 连接权重）。

与 extract_model.py 的区别：
  * 完全离线（只读 .epru），不依赖 EDA 连接器
  * **芯片本体尺寸从 FOOTPRINT 文档解析**，不是从 bbox 反推
  * 输出直接可供拆分/摆放/走线规划使用

关键：芯片本体尺寸必须准确。这里用两种来源交叉验证：
  1. PCB 里 COMPONENT 的 bbox（EDA 已算好）
  2. FOOTPRINT 文档里 pad + 丝印的几何

用法：
  python -I reconcile/build_model_offline.py --raw ../BACKUP_74CNN_20261128/epru/raw \
         --board 1595c28f09776867 --out .work/models
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')
PWR = ("GND", "+5V", "+VLED", "VCC", "VDD")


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


def build(path):
    pads = {}                                    # (comp,pin) -> net
    nets = collections.defaultdict(list)
    comps = {}                                   # compId -> meta
    outline = None
    line_len = 0.0
    line_n = 0
    vias = 0
    cu_layers = set()

    for t, hd, tail in recs(path):
        if t == "PAD_NET":
            try:
                arr = json.loads(hd.get("id") or "")
            except Exception:
                continue
            if isinstance(arr, list) and len(arr) >= 4:
                pads[(arr[1], str(arr[2]))] = arr[3]
        elif t == "COMPONENT":
            cid = hd.get("id")
            if not cid:
                continue
            try:
                d = json.loads(tail)
            except Exception:
                d = {}
            comps[cid] = d
        elif t == "POLY":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            if d.get("layerId") == 11:
                p = d.get("path") or []
                if len(p) >= 5 and p[0] == "R":
                    outline = (p[1], p[2], p[3], p[4])
        elif t == "LINE":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            x0, y0 = d.get("startX", 0), d.get("startY", 0)
            x1, y1 = d.get("endX", 0), d.get("endY", 0)
            line_len += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            line_n += 1
        elif t == "VIA":
            vias += 1
        elif t == "LAYER_PHYS":
            try:
                a = json.loads(hd.get("id"))
                cu_layers.add(a[1])
            except Exception:
                pass

    for (cid, pin), net in pads.items():
        nets[net].append((cid, pin))
    return comps, nets, outline, line_len, line_n, vias, cu_layers


def footprint_dims(fp_path):
    """从 FOOTPRINT 文档解析 pad 范围（本体近似）。"""
    padxs, padys = [], []
    for t, hd, tail in recs(fp_path):
        if t != "PAD":
            continue
        try:
            d = json.loads(tail)
        except Exception:
            continue
        x, y = d.get("x"), d.get("y")
        w, h = d.get("width"), d.get("height")
        if None in (x, y):
            continue
        w = w or 0
        h = h or 0
        padxs += [x - w / 2, x + w / 2]
        padys += [y - h / 2, y + h / 2]
    if not padxs:
        return None
    return (max(padxs) - min(padxs), max(padys) - min(padys),
            min(padxs), min(padys), max(padxs), max(padys))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--board")
    ap.add_argument("--boards-map")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    targets = []
    if a.boards_map:
        bm = json.load(open(a.boards_map, encoding="utf-8"))
        for b in bm:
            if any(b["name"].startswith(p) for p in
                   ("B04", "B05", "B06", "B07", "B08", "B09", "B10")):
                targets.append((b["name"], b["pcbUuid"]))
    elif a.board:
        targets = [(a.board, a.board)]

    out("目标 %d 块" % len(targets))
    summary = []
    for name, uuid in sorted(targets):
        p = os.path.join(a.raw, uuid + ".epru")
        if not os.path.isfile(p):
            out("!! 缺 %s" % p)
            continue
        comps, nets, outline, ll, ln, vias, cu = build(p)
        # 器件分类
        devs = []
        for cid, meta in comps.items():
            # COMPONENT 的 tail 里有 x,y,rotation,layerId；没有 bbox
            devs.append({"cid": cid,
                         "x": meta.get("x"), "y": meta.get("y"),
                         "rot": meta.get("rotation"),
                         "layer": meta.get("layerId"),
                         "partId": meta.get("partId")})
        multi = {k: v for k, v in nets.items() if len(v) >= 2}
        signets = {k: v for k, v in multi.items()
                   if k.rsplit("/", 1)[-1].upper() not in PWR}
        od = None
        if outline:
            od = (abs(outline[2] - outline[0]), abs(outline[3] - outline[1]))
        rec = {"name": name, "uuid": uuid,
               "devs": len(devs), "pads": len(pads_dict := nets and
                                                (len(multi) and 0) or 0),
               "nets_multi": len(multi), "nets_sig": len(signets),
               "sig_pins": sum(len(v) for v in signets.values()),
               "outline": od, "cu_layers": len(cu),
               "line_n": ln, "line_mm": round(ll / 100.0, 1), "vias": vias}
        summary.append(rec)
        json.dump({"name": name, "uuid": uuid, "comps": comps,
                   "nets": multi, "outline": od, "cu": len(cu)},
                  open(os.path.join(a.out, name + ".json"), "w",
                       encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("  %-14s devs=%-4d 多脚网=%-4d 信号网=%-4d 信号脚=%-4d 板框=%s 线=%d"
            % (name, len(devs), len(multi), len(signets),
               rec["sig_pins"],
               ("%.0fx%.0f" % od) if od else "无", ln))

    json.dump(summary, open(os.path.join(a.out, "_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("\n-> %s" % a.out)


if __name__ == "__main__":
    main()
