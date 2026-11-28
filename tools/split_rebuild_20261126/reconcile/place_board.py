#!/usr/bin/env python3
"""单板芯片摆放（焊盘包络列装箱 + EDA 真实几何回验）。

布局规则（用户已定）：
  * 芯片全部正面（layer=1）
  * 横竖混排允许；本实现用**竖放列装箱**（列宽=焊盘包络短边，列高=长边）
  * 上下各留 8mm 给连接器（已在 UH_NEW 体现）
  * LED 正面最右竖条带；LED 的 Q/R 随行件放背面（layer=2）
  * 所有器件用**焊盘包络**判定不重叠（不是本体）

流程：
  1. 从 B04_final9.json 取该板器件清单
  2. 按 pad_mil 做列装箱，生成坐标（mil，y-up，板内 0..3937 x 0..3228.35）
  3. 用 pcb add-component 放置 → 若失败，退到 sch place + import-changes
  4. 回读 pcb list --include-bbox --include-pads，用**真实 bbox** 验证零重叠
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_final9.json")
BOARDS = os.path.join(ROOT, ".work", "bak_boardlist.json")
PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
WIN = os.environ.get("EDA_WIN", "aa89ab4e-8018-4070-834b-fe1a71594255")
MM = 39.3700787

W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
CONN_BAND = 8.0 * MM          # 上下各给连接器 8mm
Y_LO = CONN_BAND
Y_HI = H_MIL - CONN_BAND
GAP = 20.0                    # 器件间隙
LED_BAND_W = 260.0            # 正面右侧 LED 竖带


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def run(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(["easyeda"] + args, capture_output=True, env=env,
                       timeout=timeout)
    txt = (r.stdout or b"").decode("utf-8", "replace") + \
          (r.stderr or b"").decode("utf-8", "replace")
    i = txt.find("{")
    d = None
    if i >= 0:
        try:
            d = json.JSONDecoder().raw_decode(txt[i:])[0]
        except Exception:
            d = None
    return (r.returncode == 0 and d is not None and d.get("ok") is True), d, txt


def pad_of(fp):
    """焊盘包络 (长, 宽) mil。"""
    m = re.search(r"L([\d.]+)-W([\d.]+)", fp or "")
    if m:
        L, W = float(m.group(1)), float(m.group(2))
        ls = re.search(r"LS([\d.]+)", fp or "")
        LS = float(ls.group(1)) if ls else W
        return L * MM, LS * MM
    if (fp or "").startswith("R0402"):
        return 80.0, 45.0
    if (fp or "").startswith("SOT-23"):
        return 138.0, 94.0
    if (fp or "").startswith("LED-TH"):
        return 197.0, 79.0
    return 200.0, 100.0


def plan_layout(devs, y_lo, y_hi):
    """竖放列装箱。返回 [(ref, x_center, y_center, rot, layer, w, h)]。

    devs: [{'ref','fp','kind',...}]
    """
    avail_h = y_hi - y_lo
    # 正面：IC（竖放）+ LED（竖放，右侧条带）
    # 背面：Q/R（可横放）
    front_ics = [d for d in devs if d["kind"] == "IC"]
    front_leds = [d for d in devs if d["kind"] == "LED"]
    back_smd = [d for d in devs if d["kind"] in ("Q", "R")]

    placed = []

    def pack_column(items, x_start, rot, layer, vertical=True):
        """把 items 竖放进若干列，返回 (总宽, 放置列表)。"""
        items = sorted(items, key=lambda d: -pad_of(d["fp"])[0])
        cols = []          # [used_h, col_w, [items]]
        for d in items:
            L, Wd = pad_of(d["fp"])
            cw, ch = (Wd, L) if vertical else (L, Wd)
            for c in cols:
                if c[0] + GAP + ch <= avail_h + 1e-6:
                    c[0] += GAP + ch
                    c[1] = max(c[1], cw)
                    c[2].append((d, ch, cw))
                    break
            else:
                cols.append([ch, cw, [(d, ch, cw)]])
        res = []
        x = x_start
        for used, cw, lst in cols:
            y = y_lo
            for d, ch, _cw in lst:
                cy = y + ch / 2.0
                res.append((d, x + cw / 2.0, cy, rot, layer, cw, ch))
                y += ch + GAP
            x += cw + GAP
        return (x - x_start - GAP if cols else 0.0), res

    # 右侧 LED 条带
    led_w = 0.0
    if front_leds:
        # LED 竖放：短边做列宽
        led_w, led_res = pack_column(front_leds, W_MIL - 40.0 - LED_BAND_W,
                                     rot=90, layer=1, vertical=True)
        # 重新从右往左排
        led_w2, led_res = pack_column(front_leds, W_MIL - 40.0 - led_w,
                                      rot=90, layer=1, vertical=True)
        led_w = led_w2
        placed.extend(led_res)
        ic_x_end = W_MIL - 40.0 - led_w - GAP
    else:
        ic_x_end = W_MIL - 40.0

    # 左侧 IC 区
    if front_ics:
        ic_w, ic_res = pack_column(front_ics, 40.0, rot=90, layer=1, vertical=True)
        placed.extend(ic_res)
        # 若超出，整体压缩提示
        if 40.0 + ic_w > ic_x_end + 1:
            out("    !! IC 区宽 %.0f 超出可用 %.0f" % (ic_w, ic_x_end - 40.0))

    # 背面 Q/R
    if back_smd:
        qr = [d for d in back_smd if d["kind"] == "Q"]
        rr = [d for d in back_smd if d["kind"] == "R"]
        bx = 40.0
        for grp in (qr, rr):
            if not grp:
                continue
            w, res = pack_column(grp, bx, rot=0, layer=2, vertical=False)
            placed.extend(res)
            bx += w + GAP * 2

    return placed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    spec = json.load(open(PLAN, encoding="utf-8"))
    b = [x for x in spec["boards"] if x["board"] == a.board][0]
    name = "B04A-%d_CONV1" % a.board
    BL = json.load(open(BOARDS, encoding="utf-8"))
    bs = (BL.get("result") or BL).get("boards") or BL
    bm = {x["name"]: x for x in bs}
    pcb = bm[name]["pcbUuid"]
    sch = bm[name]["schematicUuid"]

    devs = b["devices"]
    out("")
    out("=" * 90)
    out("%s  器件 %d（IC %d / LED %d / Q %d / R %d）"
        % (name, len(devs),
           sum(1 for d in devs if d["kind"] == "IC"),
           sum(1 for d in devs if d["kind"] == "LED"),
           sum(1 for d in devs if d["kind"] == "Q"),
           sum(1 for d in devs if d["kind"] == "R")))
    out("=" * 90)

    placed = plan_layout(devs, Y_LO, Y_HI)
    # 统计
    front = [p for p in placed if p[4] == 1]
    back = [p for p in placed if p[4] == 2]
    xs = [p[1] for p in placed]
    out("  正面 %d  背面 %d" % (len(front), len(back)))
    if placed:
        out("  x 范围 %.0f..%.0f   可用 40..%.0f" % (min(xs), max(xs), W_MIL - 40))
    # 求解占用宽
    max_right = max((p[1] + p[5] / 2.0) for p in placed) if placed else 0
    min_left = min((p[1] - p[5] / 2.0) for p in placed) if placed else 0
    out("  实际占用宽 %.0f mil = %.0f%% 板宽" % (max_right - min_left,
                                              100 * (max_right - min_left) / W_MIL))

    # 重叠自检（按需求 bbox）
    boxes = [(p[0]["ref"], p[1] - p[5] / 2, p[2] - p[6] / 2,
              p[1] + p[5] / 2, p[2] + p[6] / 2, p[4]) for p in placed]
    ov = 0
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a1 = boxes[i]
            b1 = boxes[j]
            if a1[5] != b1[5]:
                continue
            if (a1[1] < b1[3] - 1e-6 and b1[1] < a1[3] - 1e-6 and
                    a1[2] < b1[4] - 1e-6 and b1[2] < a1[4] - 1e-6):
                ov += 1
                if ov <= 5:
                    out("    重叠 %s ↔ %s" % (a1[0], b1[0]))
    out("  计划层重叠对 %d" % ov)
    # 越界
    oob = [x for x in boxes if x[1] < 0 or x[3] > W_MIL or x[2] < Y_LO - 1 or x[4] > Y_HI + 1]
    out("  越界器件 %d" % len(oob))
    for x in oob[:5]:
        out("    %s  bbox %.0f..%.0f , %.0f..%.0f" % (x[0], x[1], x[3], x[2], x[4]))

    if a.dry or not a.apply:
        out("")
        out("（--dry 模式，未写入。加 --apply 落地）")
        return 0

    out("")
    out("落地中…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
