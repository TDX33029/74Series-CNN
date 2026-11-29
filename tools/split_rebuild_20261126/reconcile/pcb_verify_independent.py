#!/usr/bin/env python3
"""独立校验 pcb_bN.json —— 不复用装箱器的任何几何函数。

w/h 语义（经 B01 基线与 pcb_apply.py 确认）：json 中 w/h 是旋转后实体占位
尺寸，rot 只是写给 EDA 的旋转记录。因此 bbox = x±w/2, y±h/2，不再按
rot 交换。B01 rot=90 的 DIP bbox=685x1468=geom.w90 x geom.h90 证明此约定。

用法： python -I reconcile/pcb_verify_independent.py
"""
from __future__ import annotations

import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
W, H, EDGE = 3937, 3228, 40


def box(p):
    return (p["x"] - p["w"] / 2.0, p["x"] + p["w"] / 2.0,
            p["y"] - p["h"] / 2.0, p["y"] + p["h"] / 2.0)


def main():
    d = json.load(open(os.path.join(AUTH, "pcb_b1.json"), encoding="utf-8"))
    parts = d["parts"]
    errs = []
    # 同层重叠：bbox 相交面积 > 0
    ov = []
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            a, b = parts[i], parts[j]
            if a["layer"] != b["layer"]:
                continue
            ax0, ax1, ay0, ay1 = box(a)
            bx0, bx1, by0, by1 = box(b)
            ix = min(ax1, bx1) - max(ax0, bx0)
            iy = min(ay1, by1) - max(ay0, by0)
            if ix > 1e-6 and iy > 1e-6:
                ov.append((a["ref"], b["ref"], ix, iy))
    # 越界
    out = []
    for p in parts:
        x0, x1, y0, y1 = box(p)
        if x0 < EDGE - 1e-6 or x1 > W - EDGE + 1e-6 or y0 < EDGE - 1e-6 or y1 > H - EDGE + 1e-6:
            out.append((p["ref"], (x0, x1, y0, y1)))
    # rot=90 清单
    rots = [p for p in parts if p["rot"] % 180 == 90]
    print("== rot=90 器件 (ref, x, y, w, h, bbox 四边界) ==")
    for p in rots:
        x0, x1, y0, y1 = box(p)
        print("  %-5s x=%-7.1f y=%-7.1f w=%-5s h=%-5s bbox x[%.1f,%.1f] y[%.1f,%.1f]"
              % (p["ref"], p["x"], p["y"], p["w"], p["h"], x0, x1, y0, y1))
    print("同层重叠数: %d %s" % (len(ov), ov[:5]))
    print("越界件数: %d %s" % (len(out), out[:5]))
    # 焊盘最小间距（复用真实模板，但独立计算）
    pre = json.load(open(os.path.join(AUTH, "pcb_b1_before.json"), encoding="utf-8"))
    thset = {(round(q["x"], 2), round(q["y"], 2)) for q in pre["allPads"] if q["layer"] == 12}
    tmpl = {}
    for c in pre["comps"]:
        bx = (c["bbox"]["minX"] + c["bbox"]["maxX"]) / 2.0
        by = (c["bbox"]["minY"] + c["bbox"]["maxY"]) / 2.0
        tmpl[c["des"]] = (c["rot"], [(q["x"] - bx, q["y"] - by, float(q["pad"][1]),
                                      float(q["pad"][2]),
                                      (round(q["x"], 2), round(q["y"], 2)) in thset)
                                     for q in c["pins"]])
    def rotp(dx, dy, a):
        r = math.radians(a)
        return dx * math.cos(r) - dy * math.sin(r), dx * math.sin(r) + dy * math.cos(r)
    pads = []
    for p in parts:
        old, pins = tmpl[p["ref"]]
        for dx, dy, w0, h0, th in pins:
            lx, ly = rotp(dx, dy, -old)
            nx, ny = rotp(lx, ly, p["rot"])
            sw = (old % 180) != (p["rot"] % 180)
            ww, hh = (h0, w0) if sw else (w0, h0)
            pads.append((p["ref"], th, p["layer"], p["x"] + nx, p["y"] + ny, ww, hh))
    cross = None
    for i, a in enumerate(pads):
        for b in pads[i + 1:]:
            if a[1] == b[1] or a[0] == b[0] or a[2] == b[2]:
                continue
            dx = max(0.0, abs(a[3] - b[3]) - (a[5] + b[5]) / 2.0)
            dy = max(0.0, abs(a[4] - b[4]) - (a[6] + b[6]) / 2.0)
            dist = math.hypot(dx, dy)
            if cross is None or dist < cross[0]:
                cross = (dist, a[0], b[0], a[1])
    print("异层 TH-SMD/TH-TH 最小焊盘间距: %.2f mil (%s / %s, TH侧=%s)" % cross)
    if ov or out:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
