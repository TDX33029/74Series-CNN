#!/usr/bin/env python3
"""离线建立 B04-B10 全部板的完整模型 —— 拆分/摆放/走线规划的唯一数据源。

从 .epru 原始记录直接解析，不碰 EDA 连接器。

关键数据：
  * 器件：compId -> {型号(Supplier Part), 引脚数, 引脚坐标, 网络}
  * 网表：网络名 -> [(器件, 引脚)]
  * 本体尺寸：按型号从**已知实测表**取（见 FP_BODY），
    型号不在表里的用焊盘包络 + 经验膨胀
  * 板框：从 POLY layerId=11 取

本体尺寸实测表（来源：B04-2 上通过 EDA pcb dump 拿到的真实 bbox）：
  W27C512-45Z   28脚  1468.0 x 685.0
  CD74HCT574EE4 20脚  1031.7 x 384.5
  SN74HC157N    16脚   816.8 x 356.2
  CD74HC283E    16脚   797.4 x 378.3
  SN74HC86N     14脚   798.5 x 366.5
  HLMP-S301 LED       155.0 x 55.0
  S8050 SOT-23         106.0 x 63.0   (待实测确认)
  0402 电阻             80.0 x 45.0

用法：
  python -I reconcile/model_all.py --raw ../BACKUP_74CNN_20261128/epru/raw \
         --map .work/bak_boards.json --out .work/models_all
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')
PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}

# 本体尺寸实测表 (宽 x 高)，rot=0 时沿 x 为长边
FP_BODY = {
    "W27C512": (1468.0, 685.0),
    "C19311781": (1468.0, 685.0),
    "CD74HCT574": (1031.7, 384.5),
    "SN74HC157": (816.8, 356.2),
    "CD74HC283": (797.4, 378.3),
    "SN74HC86": (798.5, 366.5),
    "HLMP-S301": (155.0, 55.0),
    "S8050": (106.0, 63.0),
    "X6522WV": (3163.0, 163.0),
}
# 引脚数 -> 默认本体尺寸（型号识别失败时）
BY_PINS = {28: (1468.0, 685.0), 20: (1031.7, 384.5),
           16: (816.8, 356.2), 14: (798.5, 366.5),
           3: (106.0, 63.0), 2: (80.0, 45.0), 64: (3163.0, 163.0)}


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


def body_of(part, npin):
    if part:
        for k, v in FP_BODY.items():
            if k.upper() in part.upper():
                return v, k
    return BY_PINS.get(npin, (300.0, 200.0)), "pins%d" % npin


def parse_board(path):
    comps = {}
    pad2net = {}
    padinfo = {}          # (comp,pin) -> {x,y,w,h,shape,hole}
    netnames = {}
    outline = None
    lines = 0
    linelen = 0.0
    vias = 0
    culayers = set()

    for t, hd, tail in recs(path):
        if t == "COMPONENT":
            cid = hd.get("id")
            if not cid:
                continue
            try:
                d = json.loads(tail)
            except Exception:
                d = {}
            attrs = d.get("attrs") or {}
            comps[cid] = {
                "x": d.get("x"), "y": d.get("y"),
                "angle": d.get("angle"), "layer": d.get("layerId"),
                "part": attrs.get("Supplier Part") or attrs.get("Device") or "",
            }
        elif t == "PAD_NET":
            try:
                a = json.loads(hd.get("id") or "")
            except Exception:
                continue
            if isinstance(a, list) and len(a) >= 4:
                pad2net[(a[1], str(a[2]))] = a[3]
        elif t == "PAD":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            cid = hd.get("id")
            # PAD 记录一般带 compId 在 tail 里
            padinfo[cid] = d
        elif t == "NET":
            try:
                a = json.loads(hd.get("id") or "")
            except Exception:
                continue
            if isinstance(a, list) and len(a) >= 2:
                netnames[a[0]] = a[0]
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
            linelen += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            lines += 1
        elif t == "VIA":
            vias += 1
        elif t == "LAYER_PHYS":
            try:
                a = json.loads(hd.get("id"))
                culayers.add(a[1])
            except Exception:
                pass

    # 引脚数
    pins_of = collections.defaultdict(set)
    for (cid, pin) in pad2net:
        pins_of[cid].add(pin)

    # 器件定型号 + 本体尺寸
    devs = []
    for cid, meta in comps.items():
        npin = len(pins_of.get(cid, ()))
        if npin == 0:
            continue
        part = meta.get("part") or ""
        (bw, bh), tag = body_of(part, npin)
        devs.append({"cid": cid, "part": part, "npin": npin,
                     "body_w": bw, "body_h": bh, "tag": tag,
                     "x": meta.get("x"), "y": meta.get("y"),
                     "angle": meta.get("angle"),
                     "layer": meta.get("layer")})

    # 网表
    nets = collections.defaultdict(list)
    for (cid, pin), net in pad2net.items():
        nets[net].append([cid, pin])

    return {"comps": comps, "devs": devs,
            "nets": {k: v for k, v in nets.items() if len(v) >= 2},
            "outline": outline, "lines": lines,
            "linelen_mm": round(linelen / 100.0, 1),
            "vias": vias, "cu_layers": len(culayers)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    bm = json.load(open(a.map, encoding="utf-8"))
    targets = [(b["name"], b["pcbUuid"]) for b in bm
               if any(b["name"].startswith(p) for p in
                      ("B04", "B05", "B06", "B07", "B08", "B09", "B10"))]

    summary = []
    out("%-14s %5s %5s %6s %8s %7s %6s %s"
        % ("board", "dev", "ic", "sigNet", "sigPin", "lineLen", "cu", "outline"))
    for name, uuid in sorted(targets):
        p = os.path.join(a.raw, uuid + ".epru")
        if not os.path.isfile(p):
            out("!! 缺 %s" % p)
            continue
        r = parse_board(p)
        r["name"] = name
        r["uuid"] = uuid
        ics = [d for d in r["devs"] if d["npin"] >= 14 and d["npin"] != 64]
        sig = {k: v for k, v in r["nets"].items()
               if k.rsplit("/", 1)[-1].upper() not in PWR_BASE}
        r["signets"] = sig
        od = None
        if r["outline"]:
            od = (abs(r["outline"][2] - r["outline"][0]),
                  abs(r["outline"][3] - r["outline"][1]))
        r["outline_mm"] = (round(od[0] / 39.37, 2), round(od[1] / 39.37, 2)) if od else None
        json.dump(r, open(os.path.join(a.out, name + ".json"), "w",
                          encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        rec = {"name": name, "uuid": uuid, "devs": len(r["devs"]),
               "ics": len(ics), "nets_multi": len(r["nets"]),
               "nets_sig": len(sig),
               "sig_pins": sum(len(v) for v in sig.values()),
               "linelen_mm": r["linelen_mm"], "cu": r["cu_layers"],
               "outline_mm": r["outline_mm"]}
        summary.append(rec)
        out("%-14s %5d %5d %6d %8d %7.0f %6d %s"
            % (name, rec["devs"], rec["ics"], rec["nets_sig"],
               rec["sig_pins"], rec["linelen_mm"], rec["cu"],
               rec["outline_mm"]))

    json.dump(summary, open(os.path.join(a.out, "_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("\n%d 块 -> %s" % (len(summary), a.out))


if __name__ == "__main__":
    main()
