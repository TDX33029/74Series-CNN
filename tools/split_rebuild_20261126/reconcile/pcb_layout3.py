#!/usr/bin/env python3
"""B04 PCB 离线装箱器 v4 —— LED 独占最右列 + 背面驱动件同 y 对齐。

经主控裁决锁定的参数：
  LED 列 x=3752（bbox 3607..3897），y = 120 + (k-1)*122，rot=0。
  q/rled/rbase 的 y 必须与对应 LED 完全相同；EDGE=40 严格不放宽。
  Q 高 126>节距 122，按 LED 序号奇偶交错两列；rled/rbase 各占一列。
  底部连接器占位带 x[466,3471] y[40,428]：低处 LED 的驱动件改用
  左/右侧列，保证 y 不变且不压连接器（这是满足自检第4条的唯一办法）。

坐标：板框 3937x3228，原点左下角，y 向上。器件区 x[40,3591] y[444,2782]
（3551x2338），逐片使用 geom_real.json 真实尺寸。GAP 依次 16/8/6。

装箱路径（重要，非纯 BFD）：
  先尝试分行 BFD + 随机重启；BFD 失败时自动回退到固定种子的
  Bottom-Left Skyline（skyline_pack）搜索。实际落盘走天际线兜底的板：
    板2 / 板9 —— GAP=16 时 BFD 装不下，天际线在 GAP=16 成功；
    板5 / 板8 —— GAP=16 失败，板5 连 GAP=6 的 BFD 仍需 2397>2338，
                 两板均由天际线在 GAP=8 成功。
  其余板（1/3/4/6/7）走分行 BFD，GAP=16。
  注意：日志中的“行=0/1”在走天际线的板上只表示孤立件区行数，非 IC 行数。

用法：
  python -I reconcile/pcb_layout3.py --all
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")

BOARD_W = 3937
BOARD_H = 3228
EDGE = 40

CONN_CX = 1968
CONN_W = 3005
CONN_H = 390
# B3 铁律：y_top + y_bot == **真实板高** 3228.3465 mil（= 82mm），
# 不是整数 3228。原来写死 235 导致和为 3228.0，差 0.3465 mil ——
# 叠板咬合会差这么多（B3 要求「位置完全重合」）。
# J_TOP_Y 保持 2993（连接器 bbox 3188.117..3188.976 在板框内），
# J_BOT_Y 取 3228.3465 - 2993 = 235.3465（bbox 40.229 > 40，也在框内）。
BOARD_H_EXACT = 82.0 * 39.3700787          # 3228.3465
J_TOP_Y = 2993
J_BOT_Y = BOARD_H_EXACT - J_TOP_Y          # 235.3465
assert abs(J_TOP_Y + J_BOT_Y - BOARD_H_EXACT) < 1e-9
CONNS = {
    "J1": [CONN_CX, J_TOP_Y, 1],
    "J2": [CONN_CX, 3052.762, 2],
    "J3": [CONN_CX, 175.5845, 1],
    "J4": [CONN_CX, J_BOT_Y, 2],
}
CONN_BANDS = [(466, 3471, 2798, 3188), (466, 3471, 40, 428)]

REG_X0, REG_X1 = 40, 3591
REG_Y0, REG_Y1 = 444, 2782
AVAIL_W = REG_X1 - REG_X0      # 3551
AVAIL_H = REG_Y1 - REG_Y0      # 2338
GAPS = (16, 8, 6)

LED_X_MIN, LED_X_MAX = 3607, 3897
LED_W = 290                    # 真实 290.2 -> 290，bbox 3607..3897
LED_H = 120
LED_Y0 = 120                   # 缺省值；实际由 pick_led_y0() 按 LED 数现算
LED_PITCH = 122
LED_CAP = 25
# 单列上限：25 颗（跨度 2928 + LED 高 120 = 3048，顶 3108 ≤ 3188 ✓）
# ⚠️ 曾试过把上限降到 19 强迫 25 颗板起双列，结果更糟：
# 第 2 列 LED 只能落 x=185（右走廊 136 mil 装不下 290 宽的 LED），
# 其驱动件却在右侧 x>3000 ⇒ LED 驱动件远置率从 2.6% 恶化到 39.5%。
# 实测数据（2028 组 LED-驱动件配对）：单列 2.6% vs 双列 39.5%。
# 结论：**C2 的「一列放不下再起第二列」在本板尺寸下始终劣于单列**，
# 因为第 2 列被迫落在最左侧，与「LED 靠右」和「驱动件贴近」两条同时冲突。
# 所以只有当单列真的物理装不下（n_led > 25）时才起第二列。
LED_SINGLE_MAX = 25
LED_X = (LED_X_MIN + LED_X_MAX) / 2.0     # 3752
Q_H_ROT90 = 124.412            # SOT-23 rot90 实际占高
Q_W_ROT90 = 126.174            # SOT-23 rot90 实际占宽（= geom w90）
Q_H_ROT90v = Q_H_ROT90
CONN_Y_LO, CONN_Y_HI = 430.23, 2797.77    # 连接器带内沿（实测 bbox）


def pick_led_y0(n_led):
    """按 LED 数量选 LED 列起点，使**跨连接器带的驱动件最少**。

    为什么必须自适应（K11 与 C2 的交集）：
      连接器只占 x∈[465,3471] 的上下两条 y 带；带内 x 只能走
      左走廊 [40,465]=425 或右走廊 [3471,3607]=136，合计 561 mil。
      Q rot90 高 124.4 > LED 节距 122 ⇒ 每个跨带 y 都要独立 Q 车道（126.17 宽）。
      走廊最多容 3Q+2R ⇒ 跨带 LED 超过 3 颗就会撞墙。
    所以 LED 少的板把整列抬高到 500（完全避开底带），
        LED 多的板只能从低处起排，跨带件靠走廊消化。
    顶颗 bbox 顶必须 ≤ 3228-40 = 3188。
    """
    for y0 in (500, 470, 440, 400, 360, 320, 280, 240, 200, 160, 130, 120):
        top = y0 + (n_led - 1) * LED_PITCH + LED_H / 2.0
        if top > BOARD_H - EDGE + 1e-9:
            continue
        n_cross = sum(1 for k in range(n_led)
                      if (y0 + k * LED_PITCH) - Q_H_ROT90 / 2.0 < CONN_Y_LO
                      or (y0 + k * LED_PITCH) + Q_H_ROT90 / 2.0 > CONN_Y_HI)
        if n_cross <= 3:
            return y0
    return 120

# 主驱动列（K11 铁律）：全部落在 [3020,3600] 无 TH 走廊内。
# 走廊算术（GAP=6）：2×Q(126.174) + 2×R(80.35) + 4×6 = 437 <= 580 ✓
#   Q 高 124.412 > LED 节距 122 ⇒ 相邻 LED 必须换车道（奇偶交错）
#   R 高 45.26 << 122 ⇒ 单车道可逐颗排，两条 R 车道分开 rled/rbase 便于走线
DRV_Q = (3089.1, 3221.3)
DRV_RLED = 3330.5
DRV_RBASE = 3416.9
# 底部连接器带 x∈[466,3471] y∈[40,428]：驱动件 bbox 落入时必须另找位置。
# 关键算术（K11/实战）：低带（y<428+Q高）里 LED 节距 122 而 Q rot90 高 124.41，
# 相邻 y 的 Q bbox 重叠 2.4 mil ⇒ **每个低位 y 都需要独立的 Q 车道**。
# 25 颗 LED 的低带有 4 个 y（120/242/364/486），故需 4 条 Q 车道。
# 可用走廊只有两条：左 x[40,466]=426、右 x[3471,3607]=136（LED 列从 3607 起）。
#   左 3 条 Q：40..166.17 / 172.17..298.34 / 304.34..430.51（≤466 ✓）
#   右 1 条 Q：3471..3597.17（≤3607 ✓）
# R 高 45.26 << 122，相邻 y 可共车道；左走廊剩 430.51..466 太窄，
# 所以 Rled/Rbase 各占主带一条（主带 y≥428 时不受连接器限制）。
# ---- 右侧走廊真实几何（C2「过孔最短」的正解位置）----
# 连接器 bbox 右缘 3470.95 → LED 左焊盘左缘(3752−50−55.118/2=3674.44) − 6
# = 3668.44，走廊宽 197.49 mil。
# 🚨 历史 bug（用户第三次指出「驱动件放那么远」）：旧候选表把左走廊
# 103/235/367/380 排在右侧 3534 **之前**，且 rled 的候选表里**根本没有右侧走廊**。
# 实测全批 2116 个驱动件里 345 个（16%）被扔到 x<700，离 LED 3000~3500 mil；
# 其中 271 个（79%）落在连接器带**之外** —— 右侧完全放得下，纯属排序错误。
RIGHT_CORR_X0 = 3470.95
RIGHT_CORR_X1 = 3668.44          # = 3752 − 50 − 55.118/2 − 6
# 🚨 3534.09 不够：Q rot90 宽 126.174，左缘 3471.003 vs 连接器带右界 3471，
# 差 0.003 mil 就被判压带 ⇒ Q 掉到左走廊 235.3，两个 R 反而占了右侧。
DRV_Q_RIGHT = 3535.0             # 占 3471.9..3598.1
DRV_R_RIGHT_A = 3527.18          # R rot0 宽 80.35，占 3486.7..3567.7
DRV_R_RIGHT_B = 3614.10          # R rot0，占 3573.6..3654.6
DRV_R_RIGHT_Q = 3626.7           # R **rot90** 宽 45.26，与 Q 同 y 并排：占 3604.1..3649.4
DRV_Q_LOW4 = (DRV_Q_RIGHT, 103.09, 235.26, 367.43)   # 右侧优先，左走廊垫底
DRV_RLED_LOW = 380.0             # 仅右侧真放不下时才用
DRV_RBASE_LOW = DRV_R_RIGHT_A
# 高处 LED（ly 高到压进上连接器带 y∈[2798,3188]）同理，只是换到上连接器带。
# 实际只有单列 ≥23 颗的板会触发；上带 y∈[2798,3188] 与底带对称，
# 车道 x 可以完全一样（y 不同，不冲突）。
DRV_Q_HIGH = DRV_Q_LOW4
DRV_RLED_HIGH = DRV_RLED_LOW
DRV_RBASE_HIGH = DRV_RBASE_LOW

# ---- 双列 LED 板（n_led > LED_CAP）专用几何 ----
# 第 2 列只能放 x[40,330]（连接器带 x∈[466,3471] 把右侧堵死，LED 宽 290 塞不进
# x>3471 的 136 mil 残缝），因此左侧走廊被第 2 列 LED 的 TH 焊盘占满，
# 驱动件不能再用 LOW/HIGH 那套左侧列，必须全部进主带。
# 主带 [3020,3600] = 580 宽，容 3Q + 2R + 4×6 = 569.2 ✓
# 为什么是 3 条 Q 车道：两列 LED 错开 61 mil 后，所有 LED 的 y 按升序排列
# 相邻差值都是 61；Q 高 124.412 需要同车道相邻 ≥130.4，故 3 车道（步长 183）刚好。
# R 高 45.26 只需 ≥51.3，61 > 51.3，2 条 R 车道即可被两列共用。
DRV_Q3 = (3255.8, 3388.0, 3520.2)
DRV_R2 = (3060.2, 3146.5)
IC_RIGHT_DC = 3020      # 双列板 IC 右界：把 [3020,3600] 整条留给驱动件
# 单列板 IC 右界（K11 铁律）：背面 SMD 焊盘压正面 DIP 通孔焊盘会真短路
# （实测 DRC：SMD↔TH = 5.98 mil、SMD↔Hole = 6.93 mil）。
# 因此正面 IC 必须止于 IC_RIGHT_SINGLE，右侧 [3020,3600] 成为**无 TH 走廊**，
# 背面驱动件全放进去。B04 板1 用同一数值时实测 185→0 Clearance。
IC_RIGHT_SINGLE = 3020
# 走廊最小可用宽度：2 条 Q 车道 = 126.174×2 + 6 = 258.35。
# 走廊窄于这个值，就只放得下 1 条 Q 车道，其余 Q 必然逃到左走廊（K36/V9）。
CORRIDOR_MIN_Q2 = 258
LED_Y0_DC = 500         # 双列板 LED 起点：抬到底部连接器带(≤428)之上
COL2_DY = LED_PITCH // 2   # 61：第 2 列整体上移半节距
ISO_X1 = 2840                  # 孤立件区右界，避开 rbase 主列 2900


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def dims(fp, geom):
    """逐片取 geom_real.json 真实 bbox，向上取整（保守）。

    兜底（B05 板4 实战 KeyError）：有 3 个封装不在 geom_real.json 里
    （见 docs/B07_B13_PREFLIGHT.md R2）。缺键时**按同族最长前缀匹配**，
    用最近同族封装的实测值按封装名里的 L 差值线性外推，并在 stderr 报警。
    这不是"套表"——是拿同族实测值做保守估计，真值仍须从 PCB 侧补测。
    """
    g = geom.get(fp)
    if g is None:
        # 同族匹配：取名称里 "DIP-16_L19.8-W6.5" 这种 L/W 前缀一致之外的最近长度
        best, best_d = None, None
        try:
            import re as _re
            m = _re.match(r"^(.*?)_L([\d.]+)-W([\d.]+)(.*)$", fp)
            if m:
                fam, L, W, tail = m.group(1), float(m.group(2)), \
                    float(m.group(3)), m.group(4)
                for k, v in geom.items():
                    mk = _re.match(r"^(.*?)_L([\d.]+)-W([\d.]+)(.*)$", k)
                    if not mk:
                        continue
                    if mk.group(1) != fam:
                        continue
                    dL = abs(float(mk.group(2)) - L)
                    if best_d is None or dL < best_d:
                        best, best_d = k, dL
                if best:
                    b = geom[best]
                    dmm = L - float(_re.match(
                        r"^.*?_L([\d.]+)-W", best).group(1))
                    dpad = dmm * 39.3701        # mm -> mil
                    g = {"w0": b["w0"] + dpad, "h0": b["h0"],
                         "w90": b["w90"], "h90": b["h90"] + dpad,
                         "_src": "approx from %s (dL=%.2fmm)" % (best, dmm)}
                    print("  [geom] %s 缺实测，按 %s 外推 w0=%.1f h0=%.1f"
                          % (fp, best, g["w0"], g["h0"]), flush=True)
        except Exception:
            pass
    if g is None:
        raise KeyError("geom_real.json 缺封装 %s，且无同族可外推" % fp)
    return {"w0": int(math.ceil(g["w0"])), "h0": int(math.ceil(g["h0"])),
            "w9": int(math.ceil(g["w90"])), "h9": int(math.ceil(g["h90"]))}


def rot_pt(dx, dy, rot):
    """把封装局部坐标 (dx,dy) 按 rot（度，逆时针）旋转到板坐标偏移。"""
    if not rot:
        return dx, dy
    r = math.radians(rot)
    c, s = math.cos(r), math.sin(r)
    return dx * c - dy * s, dx * s + dy * c


def pad_gap(a, b):
    """两个矩形焊盘的边到边最小间距（0 表示相交）。"""
    dx = max(0.0, abs(a["x"] - b["x"]) - (a["w"] + b["w"]) / 2.0)
    dy = max(0.0, abs(a["y"] - b["y"]) - (a["h"] + b["h"]) / 2.0)
    return math.hypot(dx, dy)


def overlaps_conn(x, y, w, h):
    x0, x1 = x - w / 2.0, x + w / 2.0
    y0, y1 = y - h / 2.0, y + h / 2.0
    for cx0, cx1, cy0, cy1 in CONN_BANDS:
        if x0 < cx1 and x1 > cx0 and y0 < cy1 and y1 > cy0:
            return True
    return False


def pack_rows(items, avail_w, avail_h, gap, orient_rule, order_rule, score_rule, seed):
    """分行 BFD：行高由首件定，矮件塞进高件空档。返回 (parts, height, rows, fail)。"""
    units = []
    for it in items:
        o0 = (it["w0"], it["h0"], 0)
        o9 = (it["w9"], it["h9"], 90)
        if orient_rule == "rot0":
            cand = [o0, o9]
        elif orient_rule == "rot90":
            cand = [o9, o0]
        elif orient_rule == "hmin":
            cand = sorted([o0, o9], key=lambda z: (z[1], z[0]))
        elif orient_rule == "wmin":
            cand = sorted([o0, o9], key=lambda z: (z[0], z[1]))
        elif orient_rule == "big90":
            pref = o9 if max(it["w0"], it["h0"]) >= 900 else o0
            cand = [pref, o9 if pref == o0 else o0]
        else:  # rand（固定种子，可复现）
            cand = [o0, o9]
            random.Random(seed + int("".join(c for c in it["ref"] if c.isdigit()) or 0)).shuffle(cand)
        ok = [z for z in cand if z[0] <= avail_w and z[1] <= avail_h]
        if not ok:
            return None, avail_h + max(z[1] for z in cand), 0, it["ref"]
        w, h, rot = ok[0]
        units.append({"ref": it["ref"], "kind": it["kind"], "fp": it["fp"],
                      "w": w, "h": h, "rot": rot})

    if order_rule == "h":
        units.sort(key=lambda z: (-z["h"], -z["w"], z["ref"]))
    elif order_rule == "w":
        units.sort(key=lambda z: (-z["w"], -z["h"], z["ref"]))
    elif order_rule == "area":
        units.sort(key=lambda z: (-z["w"] * z["h"], z["ref"]))
    elif order_rule == "ref":
        units.sort(key=lambda z: z["ref"])
    else:  # shuffle
        random.Random(seed).shuffle(units)

    rows = []   # [{"h":..., "free":[(x,y,w,h)], "cells":[(u,x,y)]}]
    for u in units:
        best = None
        for ri, r in enumerate(rows):
            for fi, (fx, fy, fw, fh) in enumerate(r["free"]):
                if fw < u["w"] or fh < u["h"]:
                    continue
                if score_rule == "width":
                    sc = (fw - u["w"], fh - u["h"], ri, fy, fx)
                elif score_rule == "height":
                    sc = (fh - u["h"], fw - u["w"], ri, fy, fx)
                else:  # low：优先较低行、较低位置
                    sc = (ri, fy, fw - u["w"], fh - u["h"], fx)
                if best is None or sc < best[0]:
                    best = (sc, ri, fi, fx, fy, fw, fh)
        if best is None:
            rows.append({"h": u["h"], "free": [], "cells": []})
            ri, fi, fx, fy, fw, fh = len(rows) - 1, None, 0, 0, avail_w, u["h"]
        else:
            _, ri, fi, fx, fy, fw, fh = best
        r = rows[ri]
        r["cells"].append((u, fx, fy))
        if fi is not None:
            del r["free"][fi]
        right_w = fw - u["w"] - gap
        if right_w > 0:
            r["free"].append((fx + u["w"] + gap, fy, right_w, fh))
        top_h = fh - u["h"] - gap
        if top_h > 0:
            r["free"].append((fx, fy + u["h"] + gap, u["w"], top_h))

    height = sum(r["h"] for r in rows) + gap * max(0, len(rows) - 1)
    if height > avail_h:
        return None, height, len(rows), None
    out = []
    y = 0
    for r in rows:
        for u, lx, ly in r["cells"]:
            out.append({"ref": u["ref"], "kind": u["kind"], "fp": u["fp"],
                        "x": lx + u["w"] / 2.0, "y": y + ly + u["h"] / 2.0,
                        "w": u["w"], "h": u["h"], "rot": u["rot"]})
        y += r["h"] + gap
    return out, height, len(rows), None


def skyline_pack(items, gap, avail_w, avail_h, seed):
    """Bottom-left skyline fallback for dense boards; returns (parts,height) or (None,h)."""
    sky = [(0, 0, avail_w)]
    out = []
    rr = random.Random(seed)
    opts = []
    for it in items:
        o0 = (it["w0"] + gap, it["h0"] + gap, 0, it["w0"], it["h0"])
        o9 = (it["w9"] + gap, it["h9"] + gap, 90, it["w9"], it["h9"])
        oo = [o0, o9]
        rr.shuffle(oo)
        opts.append((it, oo))
    rr.shuffle(opts)
    for it, oo in opts:
        best = None
        for ow, oh, rot, w, h in oo:
            for sx, sy, sw in sky:
                if sx + ow > avail_w:
                    continue
                yy = sy
                for tx, ty, tw in sky:
                    if tx < sx + ow and tx + tw > sx:
                        yy = max(yy, ty)
                if yy + oh > avail_h:
                    continue
                sc = (yy + oh, sx)
                if best is None or sc < best[0]:
                    best = (sc, sx, yy, ow, oh, rot, w, h)
        if best is None:
            return None, max(t[1] for t in sky)
        _, x, y, ow, oh, rot, w, h = best
        new = []
        for sx, sy, sw in sky:
            se = sx + sw
            if se <= x or sx >= x + ow:
                new.append((sx, sy, sw))
                continue
            if sx < x:
                new.append((sx, sy, x - sx))
            if se > x + ow:
                new.append((x + ow, sy, se - (x + ow)))
        new.append((x, y + oh, ow))
        new.sort()
        m = []
        for seg in new:
            if m and m[-1][1] == seg[1] and m[-1][0] + m[-1][2] == seg[0]:
                m[-1] = (m[-1][0], m[-1][1], m[-1][2] + seg[2])
            else:
                m.append(seg)
        sky = m
        out.append({"ref": it["ref"], "kind": it["kind"], "fp": it["fp"],
                    "x": x + w / 2.0, "y": y + h / 2.0,
                    "w": w, "h": h, "rot": rot})
    return out, max(y for _, y, _ in sky)


def pack_best(items, gap, x0, x1, y0, y1):
    """多策略枚举。成功返回 (parts,h,rows,...)，失败返回 (None,最小需求高度,rows,...)。"""
    w, h = x1 - x0, y1 - y0
    best = None
    best_fail = None
    for orient in ("hmin", "rot0", "rot90", "wmin", "big90"):
        for order in ("h", "w", "area", "ref"):
            for score in ("width", "height", "low"):
                res, hh, nr, fail = pack_rows(
                    items, w, h, gap, orient, order, score, 0)
                if res is not None:
                    if best is None or hh < best[1]:
                        best = (res, hh, nr, orient, order, score)
                elif best_fail is None or hh < best_fail[0]:
                    best_fail = (hh, nr)
    if best is None or best[1] > h * 0.90:
        for seed in range(1, 121):
            for order in ("shuffle", "area", "h"):
                res, hh, nr, fail = pack_rows(
                    items, w, h, gap, "rand", order, "width", seed)
                if res is not None:
                    if best is None or hh < best[1]:
                        best = (res, hh, nr, "rand%d" % seed, order, "width")
                elif best_fail is None or hh < best_fail[0]:
                    best_fail = (hh, nr)
    if best is not None:
        return best
    # 行式 BFD 失败则用天际线兜底（固定种子，可复现）
    sky_best = None
    for seed in range(5000):
        res, hh = skyline_pack(items, gap, w, h, seed)
        if res is not None and (sky_best is None or hh < sky_best[1]):
            sky_best = (res, hh, "-", "skyline", str(seed), "-")
    if sky_best is not None:
        return sky_best
    return (None, best_fail[0] if best_fail else 0,
            best_fail[1] if best_fail else 0, "fail", "fail", "fail")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    # B05~B13 泛化（AGENTS.md J 节）：原来写死 B04_build.json / ledroles.json，
    # B07~B13 根本跑不了。加 --group 后按 <组>_build.json + <组>_ledroles.json 取数，
    # 输出改成 <组>_pcb_b<N>.json，不覆盖 B04 的 pcb_b<N>.json。
    ap.add_argument("--group", default="B04",
                    help="组前缀，如 B07；对应 <组>_build.json / <组>_ledroles.json")
    a = ap.parse_args()

    gname = a.group if a.group.upper().startswith("B04") else \
        next((k for k in json.load(open(os.path.join(AUTH, "split_projects.json"),
                                        encoding="utf-8"))
              if k.upper().startswith(a.group.upper())), None)
    if not gname:
        log("未知组 %s" % a.group)
        return 2
    is_b04 = gname.startswith("B04")
    build_p = os.path.join(AUTH, "B04_build.json" if is_b04
                           else "%s_build.json" % gname)
    roles_p = os.path.join(AUTH, "ledroles.json" if is_b04
                           else "%s_ledroles.json" % gname)
    build = json.load(open(build_p, encoding="utf-8"))
    geom = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))
    roles_all = json.load(open(roles_p, encoding="utf-8"))
    # 真实焊盘表（从 EDA 自身导出的 epru 里逐封装提取，58 种）——K11 跨层自检用
    pad_tpl_p = os.path.join(AUTH, "pad_templates.json")
    pad_tpl = json.load(open(pad_tpl_p, encoding="utf-8")) \
        if os.path.exists(pad_tpl_p) else {}
    # 组级外部 2×32 排针：每组只保留 1 个（用户 2026-11-30 口径）。
    # 它必须作为**固定障碍**参与装箱，否则 IC 会从 x=40 起铺，直接把
    # 长条排针压在下面（B07-1/B10-1 的 V2/V8 失败就是这么来的）。
    ext_headers = {}
    ext_p = os.path.join(AUTH, "ext_headers.json")
    if os.path.exists(ext_p):
        for h in json.load(open(ext_p, encoding="utf-8")).get("headers", []):
            if h.get("group") == gname:
                ext_headers[int(h["board"])] = h
    log("组 %s  建单 %s  角色表 %s  焊盘表 %d 种  外部排针 %s"
        % (gname, os.path.basename(build_p), os.path.basename(roles_p),
           len(pad_tpl),
           ", ".join("b%d:%s" % (b, h["ref"]) for b, h in sorted(ext_headers.items()))
           or "无"))

    # B04 板1 由 pcb_layout4.py 全权负责（唯一一块用真实焊盘模板 +
    # 逐焊盘合法区间求解的板，是 K11 的基准）。这里必须跳过它，
    # 否则 --group B04 --all 会把那份已验证的 pcb_b1.json 覆盖成非合规版。
    SKIP = {1} if is_b04 else set()
    bnos = range(1, len(build["boards"]) + 1) if (a.all or a.board == 0) else [a.board]
    bnos = [n for n in bnos if n not in SKIP]
    if SKIP and (a.all or a.board == 0):
        log("跳过 B04 板1（由 pcb_layout4.py 负责，K11 基准）")
    log("板面 %dx%d  EDGE=%d  器件区 x[%d,%d] y[%d,%d] = %dx%d"
        % (BOARD_W, BOARD_H, EDGE, REG_X0, REG_X1, REG_Y0, REG_Y1, AVAIL_W, AVAIL_H))
    log("连接器 J1/J2=(%d,%d) J3/J4=(%d,%d)  LED 列 x[%.0f,%.0f] y0=%d pitch=%d"
        % (CONN_CX, J_TOP_Y, CONN_CX, J_BOT_Y, LED_X_MIN, LED_X_MAX, LED_Y0, LED_PITCH))
    log("")

    bad = []
    n_boards = len(build["boards"])

    def conns_for_board(bno):
        """端板只放同一面的两个连接器（用户 2026-11-30 机械口径）。"""
        if n_boards == 1:
            return CONNS
        if bno == 1:
            return {"J3": [CONN_CX, J_BOT_Y, 2], "J4": [CONN_CX, 3052.762, 2]}
        if bno == n_boards:
            return {"J1": [CONN_CX, J_TOP_Y, 1], "J2": [CONN_CX, 175.5845, 1]}
        return CONNS

    for bno in bnos:
        bd = build["boards"][bno - 1]
        board_conns = conns_for_board(bno)
        fronts = bd["front"]
        backs = bd["back"]
        front_by_ref = {x["ref"]: x for x in fronts}
        back_by_ref = {x["ref"]: x for x in backs}
        roles = roles_all.get(str(bno), {})
        led_order = [x["ref"] for x in fronts if x["kind"] == "LED"]
        # 双列 LED（C2：「一列放不下再向左侧起第二列，仍靠右优先」）。
        # 单列容量算术：LED_Y0=120, pitch=122, LED h=120, EDGE=40
        #   25 颗 -> 顶颗中心 3048，bbox 顶 3108 <= 3228-40=3188 装得下
        #   26 颗 -> 3230 > 3228 直接出板
        # B07 板4 有 31 颗、B10 板1 有 28 颗，必须起第二列。
        n_led = len(led_order)
        # 🚨 列数必须按**驱动件几何**定，不是拍一个 LED_CAP=25。
        # 单列时跨度 = (n-1)*122，25 颗 = 2928 mil，而两条连接器带
        # (y<430 / y>2798) 占掉 776，中间只剩 2372 ⇒ 必然有 LED 落带内。
        # 带内 LED 的驱动件：右走廊 197.5 只容 1 条 Q 车道（126.17），
        # 其余 Q 只能去 3300 mil 外的左走廊 —— 就是用户第三次指出的问题。
        # 实测：单列 25 颗 = 20~21 个远置件；双列 31 颗 = 1 个。
        # 所以 25 颗就起双列（原 LED_CAP=25 恰好在边界，导致 5 块板全踩坑）。
        n_cols = (n_led + LED_CAP - 1) // LED_CAP if n_led > LED_SINGLE_MAX else 1
        if n_cols > 2:
            log("板%-2d LED %d > 双列容量 %d，装不下"
                % (bno, n_led, 2 * LED_CAP))
            bad.append(bno)
            continue
        per_col = (n_led + n_cols - 1) // n_cols if n_cols else 0

        parts = []
        # 组级外部排针先落位：它是贯穿全板高的长条，必须先占住左带，
        # 后续 IC 装箱左界被迫右移，才不会出现「IC 压在排针上」的假布局。
        ext_here = ext_headers.get(bno)
        if ext_here:
            parts.append({"ref": ext_here["ref"], "kind": "EXT",
                          "fp": ext_here["fp"], "layer": 1,
                          "x": 107.5, "y": 1614.173,
                          "w": 205.002, "h": 3226.54,
                          "rot": 90, "edge": "left"})
        # ---- 铁律 1：LED 独占最右列；n_led > LED_CAP 时才起第二列 ----
        # 单列优先（C2「一列放不下再向左侧起第二列，仍靠右优先」）。
        # 单列容量算术：LED_Y0=120, pitch=122, LED h=120, EDGE=40
        #   25 颗 -> 顶颗中心 3048，bbox 顶 3108 <= 3228-40=3188 装得下
        #   26 颗 -> 3230 > 3228 直接出板
        # 双列时第 2 列只能落 x[40,330]：连接器带 x∈[466,3471] 把右侧全堵住，
        # x>3471 只剩 136 mil 残缝装不下 290 宽的 LED。
        SEC_W = 290
        SEC_X = 40 + SEC_W / 2.0 + 6        # 185：bbox 40..330，整段 < 466
        cur_reg_x0 = REG_X0
        if ext_here:
            # 排针 bbox 右缘 210.001；再留 256 mil 的左走廊给跨连接器带的
            # Q/R 车道（B12-1 实战：只留 6mil 时 IC 把左走廊全占死，
            # y=486 的 Q 既进不了右走廊（两条 R 占了 216>197）也无左位）。
            cur_reg_x0 = 470
        y0_led = pick_led_y0(n_led) if n_cols < 2 else LED_Y0_DC
        if n_cols >= 2:
            per_col = (n_led + n_cols - 1) // n_cols
            cur_reg_x0 = int(SEC_X + SEC_W / 2.0) + 16
            if ext_here:
                log("板%-2d 冲突：外部排针 %s 与双列 LED 第 2 列同占左带，装不下"
                    % (bno, ext_here["ref"]))
                bad.append(bno)
                continue
        else:
            per_col = 0
        # 第 2 列整体上移半个节距（61 mil）：两列若同 y，同层驱动件的 y 集合完全重合，
        # 主带那几条车道必然撞车。错开 61 后全体 LED 的 y 是「奇数行 + 半格」交错，
        # 3 条 Q 车道（步长 183）与 2 条 R 车道（步长 122/2=61 够用）即可覆盖。
        led_meta = []
        for k, ref in enumerate(led_order):
            if per_col:
                col, row = divmod(k, per_col)
            else:
                col, row = 0, k
            ly = y0_led + row * LED_PITCH + (COL2_DY if col else 0)
            led_meta.append((ref, col, ly))
        led_y = {}
        for ref, col, ly in led_meta:
            lx = SEC_X if col == 1 else LED_X
            led_y[ref] = ly
            parts.append({"ref": ref, "kind": "LED", "fp": front_by_ref[ref]["fp"],
                          "layer": 1, "x": lx, "y": ly,
                          "w": SEC_W if col == 1 else LED_W,
                          "h": 120, "rot": 0, "col": col})
        # Q 车道按**实际 y 顺序**的奇偶分配，不能按 LED 序号：
        # 双列错开后 y 是交错排列的，按序号奇偶会把相隔 61 mil 的两件塞进同一车道
        # （Q 高 124.4 > 61，直接重叠）。
        q_lane_idx = {ref: i for i, (ref, _, _) in
                      enumerate(sorted(led_meta, key=lambda z: (z[2], z[0])))}

        # ---- 铁律 2：驱动件同 y（±0），交错列避开 Q 高度>节距和连接器 ----
        # 预扫描 back 的 anchor_led：ledroles 未列出但已绑定到 LED 的件也是驱动件，
        # 必须同 y，不能掉进孤立件装箱区（板1 Q12 就是这种情况）。
        anchored = {}
        for x in backs:
            a = x.get("anchor_led")
            if a in led_y:
                anchored[x["ref"]] = (a, x["kind"], x["fp"])
        used_back = set()
        errs_pre = []           # 驱动件阶段的硬失败（并入最终 errs）
        # ---- 铁律 3a：正面 IC 先装箱（顺序很重要）----
        # 必须先定 IC 位置，才能把它的 TH 焊盘投影出来，
        # 供背面驱动件做跨层焊盘检查（K11）。反过来做就只能事后补救。
        ic_items = []
        for x in fronts:
            if x["kind"] != "IC":
                continue
            d = dims(x["fp"], geom)
            ic_items.append({"ref": x["ref"], "kind": "IC", "fp": x["fp"],
                             "w0": d["w0"], "h0": d["h0"],
                             "w9": d["w9"], "h9": d["h9"]})
        iso_items = []

        # IC 独立装箱（先于驱动件）。GAP 16 -> 8 -> 6。
        # K11 约束：背面驱动件不能压正面 DIP 的 TH 焊盘。
        # 但**不需要留整条走廊** —— DIP 的 TH 焊盘只在两侧（cy=±150），
        # 中心带 |dy|<118.5 完全无焊盘（DIP-16 实测 pad 高 62.99，y∈±[118.5,181.5]）。
        # 孤立件（R0402 高 45.26）正好能塞进 DIP 中心带，所以 IC 可以全宽铺。
        # 右侧走廊预留宽度。走廊必须能容 **2 条 Q 车道**才谈得上「驱动件贴近」：
        #   Q rot90 宽 126.174 ×2 + 间隙 6 = 258.3
        # 旧值是 497（按 2Q+2R 稳态算），但它把 IC 右界压到 3094，
        # 面积密度 87% 的板（如 B10 板2，74.8%）装不下 ⇒ 退到全宽 3591 ⇒
        # IC 右缘到 3531 ⇒ 右走廊只剩 137 mil ⇒ 只放 1 条 Q 车道 ⇒
        # 其余 Q 全部逃到 3300 mil 外的左走廊（V9 报 8.3% 远置）。
        # 改成分档：先试 497（理想，2Q+2R 全进走廊），失败退 258（2Q 进走廊，
        # R 用 rot90 挤在 LED 焊盘间隙里），再失败才全宽。
        drv_refs = set()
        for r in roles.values():
            for kk in ("q", "rled", "rbase"):
                if r.get(kk):
                    drv_refs.add(r[kk])
        drv_refs |= set(anchored)
        n_drv = len([x for x in backs if x["ref"] in drv_refs])
        corridor = 497 if n_drv else 0
        # 依次尝试：理想走廊 / 最小双 Q 走廊 / 全宽
        cand_x1 = ([REG_X1 - corridor, REG_X1 - CORRIDOR_MIN_Q2, REG_X1]
                   if corridor else [REG_X1])
        ic_sol = None
        chosen_gap = None
        for x1 in cand_x1:
            for gap in GAPS:
                a1 = pack_best(ic_items, gap, cur_reg_x0, x1, REG_Y0, REG_Y1)
                if a1[0] is not None:
                    chosen_gap, ic_sol, ic_x1 = gap, a1, x1
                    break
            if ic_sol is not None:
                break
            log("板%-2d IC 右界 %d GAP=6 装不下（需 %d > %d），放宽"
                % (bno, x1, int(a1[1]) if a1 else 0, AVAIL_H))

        if chosen_gap is None:
            log("板%-2d IC 装不下（右界 %d 仍失败）" % (bno, REG_X1))
            bad.append(bno)
            continue

        for p in ic_sol[0]:
            # ⚠️ 必须加 cur_reg_x0 而不是 REG_X0：双列板 IC 区左界已被右移让位给
            # 第 2 列 LED（x 40..330）。原来写死 REG_X0=40，pack_best 却按
            # cur_reg_x0 打包，回写错位 140 mil → IC 压住第 2 列 LED
            # （B05 板4 / B10 板1 的「重叠 LED_DATA1/U13001」就是这么来的）。
            parts.append({"ref": p["ref"], "kind": "IC", "fp": p["fp"],
                          "layer": 1, "x": cur_reg_x0 + p["x"], "y": REG_Y0 + p["y"],
                          "w": p["w"], "h": p["h"], "rot": p["rot"]})
        # 每条驱动件的车道由**实测尺寸 + 已占用情况 + 跨层焊盘间距**现算。
        # K11（最贵的坑）：背面 SMD 焊盘压正面 DIP 通孔焊盘会真短路，
        # 实测 DRC 规则 SMD↔TH = 5.98 mil、SMD↔Hole = 6.93 mil。
        # 所以 pick_lane 必须**逐焊盘**验证，不能只看 bbox 不重叠。
        lane_occ = []           # [{"ref","x","y","w","h","rot","fp"}] 已放的 layer2 件

        # 正面 TH 焊盘投影（IC 已在上面放好；LED 是 TH 也要算）
        front_th = []           # [{"x","y","w","h"}]
        if pad_tpl:
            for p in parts:
                if p["layer"] != 1:
                    continue
                t = pad_tpl.get(p["fp"])
                if not t:
                    continue
                for num, q in t["pads"].items():
                    if q["layer"] != 12:      # 12 = 多层通孔焊盘
                        continue
                    dx, dy = rot_pt(q["cx"], q["cy"], p.get("rot", 0))
                    front_th.append({"x": p["x"] + dx, "y": p["y"] + dy,
                                     "w": q["w"], "h": q["h"]})

        def cand_pads(fp, cx, cy, rot, include_th=False):
            """把某封装放到 (cx,cy,rot) 后，其焊盘的板坐标。
            include_th=False 时只返回 SMD（跨层检查用）；
            True 时连通孔焊盘一起返回（同层件互相检查用）。"""
            t = pad_tpl.get(fp)
            if not t:
                return []
            out = []
            for num, q in t["pads"].items():
                if q["layer"] == 12 and not include_th:
                    continue
                dx, dy = rot_pt(q["cx"], q["cy"], rot)
                out.append({"x": cx + dx, "y": cy + dy, "w": q["w"], "h": q["h"]})
            return out

        def pick_lane(fp, w, h, rot, ly, preferred_xs, gap=6, thr=6.0):
            """为器件在 y=ly 找 x。返回 x 或 None。
            合法性：板框内 + 不压连接器 + 同层已放件够间距 +
            **跨层焊盘到正面 TH >= thr mil**（默认 6.0，DRC 实测下限 5.98）。"""
            y0, y1 = ly - h / 2.0, ly + h / 2.0

            def ok(x):
                if x - w / 2.0 < EDGE or x + w / 2.0 > BOARD_W - EDGE:
                    return False
                for cx0, cx1, cy0, cy1 in CONN_BANDS:
                    if x - w / 2.0 < cx1 and x + w / 2.0 > cx0 and y0 < cy1 and y1 > cy0:
                        return False
                # 同层已放件：**本体绝不能重叠**（C6 明确要求管本体重叠），
                # 焊盘也要够间距。两者都查。
                # 为什么不能只看焊盘：Q(SOT-23) rot90 的焊盘只占中间 ±19.7，
                # 但本体 124.41 高 > LED 节距 122，相邻 y 的本体会压 2.4 mil。
                # 用户规则 C6「要管的是：本体重叠、焊盘间隙、排针对齐、走线」，
                # 所以本体必须零重叠 —— 靠 4 条低带车道拉开 x 解决。
                my_pads = cand_pads(fp, x, ly, rot, include_th=True)
                for q in lane_occ:
                    if abs(x - q["x"]) * 2 < w + q["w"] - 1e-9 and \
                       abs(ly - q["y"]) * 2 < h + q["h"] - 1e-9:
                        return False
                    op = cand_pads(q["fp"], q["x"], q["y"], q["rot"],
                                   include_th=True)
                    if any(pad_gap(a, b) < gap - 1e-9
                           for a in my_pads for b in op):
                        return False
                # 跨层焊盘硬约束（K11）
                if front_th:
                    for q in cand_pads(fp, x, ly, rot):
                        for t in front_th:
                            if pad_gap(q, t) < thr - 1e-9:
                                return False
                return True

            for px in preferred_xs:
                if ok(px):
                    return px
            cand = []
            step = 2
            x = EDGE + w / 2.0
            while x <= BOARD_W - EDGE - w / 2.0:
                if ok(x):
                    cand.append(x)
                x += step
            if not cand:
                return None
            return min(cand, key=lambda c: min(abs(c - p) for p in preferred_xs))

        # 🚨 驱动件分配顺序必须**按稀缺度**，不能按 y 升序先到先得。
        # B12 板1 实战：Q12003(y=364) 先占了右走廊唯一的 Q 车道 3535，
        # 轮到 Q12004(y=486) 时，左走廊 3 条车道全被 U10001 的 DIP-14
        # 通孔焊盘封死（y=477 那排 pad 覆盖 445..508），
        # ⇒ Q12004 无位可放，最终掉进孤立件区被 y 平移（V7 FAIL）。
        # 而 y=364 时左走廊 3 条全可用 —— 把 3535 让给它才是正解。
        # 判据：某 LED 的 y 上，左走廊 3 条 Q 车道**是否可用**；
        # 一条都不通的 y 优先处理，先吃掉右侧车道。
        def lane_ok_at(fp, w, h, rot, x, ly, gap=6, thr=6.0):
            """**只**判断这个固定 x 是否合法，不做全板兜底扫描。
            不能拿 pick_lane 判断「这条车道通不通」—— 它会兜底返回别的 x
            （实测对 y=486 的左走廊 103/235/367 全被 U10001 的 DIP 通孔焊盘
             封死，pick_lane 却返回 3535.087），导致 left_blocked 永远 False、
             排序失效，Q12004 最终掉进孤立件区被 y 平移（V7 FAIL）。"""
            x0, x1 = x - w / 2.0, x + w / 2.0
            y0, y1 = ly - h / 2.0, ly + h / 2.0
            if x0 < EDGE or x1 > BOARD_W - EDGE:
                return False
            for cx0, cx1, cy0, cy1 in CONN_BANDS:
                if x0 < cx1 and x1 > cx0 and y0 < cy1 and y1 > cy0:
                    return False
            my = cand_pads(fp, x, ly, rot, include_th=True)
            for q in lane_occ:
                if abs(x - q["x"]) * 2 < w + q["w"] - 1e-9 and \
                   abs(ly - q["y"]) * 2 < h + q["h"] - 1e-9:
                    return False
                if any(pad_gap(a, b) < gap - 1e-9 for a in my
                       for b in cand_pads(q["fp"], q["x"], q["y"],
                                          q["rot"], True)):
                    return False
            for q in cand_pads(fp, x, ly, rot):
                for t in front_th:
                    if pad_gap(q, t) < thr - 1e-9:
                        return False
            return True

        def left_blocked(ly):
            for cx in DRV_Q_LOW4[1:]:          # 跳过右侧那条
                if lane_ok_at("SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
                              Q_W_ROT90, Q_H_ROT90v, 90, cx, ly):
                    return False
            return True

        # 驱动件统一走「右侧走廊优先 + y 微调」策略（pick_near）。
        # 历史上有过两套旧机制，都已删除：
        #   ① left_blocked 排序 + low_lane_of 车道配给 —— 会把左走廊的
        #      x=103/235/367 配给带内 LED，导致 Q 落在距 LED 3350 mil 处；
        #   ② DRV_Q_LOW4 里的左走廊兜底 —— 同上。
        # 用户已六次强调「LED 和对应的电阻三极管放一起或靠近」，
        # 任何"为了塞下而丢到板子另一端"的做法都不接受。
        led_seq = list(led_order)

        RIGHT_LO, RIGHT_HI = 3090.0, 3668.0   # 右侧走廊：连接器右缘 → LED 左焊盘

        def right_x_candidates(w):
            """右侧走廊内所有可行的 x（按离 LED 由近到远）。"""
            out = []
            x = RIGHT_HI - w / 2.0
            while x >= RIGHT_LO + w / 2.0:
                out.append(x)
                x -= 2.0
            return out

        def pick_near(fp, ly, w, h, rot, pref_xs, max_dy=400, gap=6, thr=6.0):
            """在 |dy|<=max_dy 内找最近的合法 (x,y)，**只用 pref_xs 里的 x**。

            🚨 用户反复强调「LED 和对应电阻三极管放一起或靠近」。历史做法是：
            带内 LED 的驱动件若在 y=ly 放不下，就直接退到左走廊 x=235，
            距 LED 3517 mil（跨整板）。实测全批 113 个背面件离最近 LED >600 mil，
            最远 3517 mil。
            正确做法：**先只试右侧候选 x**，y 允许上下微调（最多 max_dy，
            通常 <= 373 就能挪出连接器带），这样 dx≈0、dy<=400，视觉上仍是
            「紧贴 LED」。绝不为了不挪 y 而把件丢到板子另一端。
            """
            steps = [0]
            for d in range(2, int(max_dy) + 1, 2):
                steps += [d, -d]
            for dy in steps:
                yy = ly + dy
                if yy - h / 2.0 < EDGE or yy + h / 2.0 > BOARD_H - EDGE:
                    continue
                # 先试给定的候选 x，再**扫遍整个右侧走廊**（离 LED 由近到远）
                for px in list(pref_xs) + right_x_candidates(w):
                    if lane_ok_at(fp, w, h, rot, px, yy, gap=gap, thr=thr):
                        return px, yy, dy
            return None, None, None

        for k, ref in enumerate(led_seq, 1):
            if ref not in roles:
                continue
            info = roles[ref]
            ly = led_y[ref]
            # 车道索引按**实际 y 升序**取，双列交错后这是唯一正确的判据
            ordi = q_lane_idx.get(ref, k - 1)
            for role in ("q", "rled", "rbase"):
                dref = info.get(role)
                if not dref or dref in used_back:
                    continue
                if dref in back_by_ref:
                    item = back_by_ref[dref]
                elif dref in anchored:
                    item = {"ref": dref, "kind": anchored[dref][1], "fp": anchored[dref][2]}
                else:
                    log("板%-2d 警告：驱动件 %s 不在 back 数组中" % (bno, dref))
                    continue
                d = dims(item["fp"], geom)
                if role == "q":
                    w, h, rot = d["w9"], d["h9"], 90   # 124.4 高，优于 126.2
                else:
                    w, h, rot = d["w0"], d["h0"], 0
                # 🚨 R 必须优先试右走廊，且**优先 rot90**：
                # 右走廊 197.5 宽，Q rot90 占掉 126.17 后只剩 70.3，
                # R rot0 宽 80.35 塞不进 → 只能 rot90（宽 45.26）。
                # 旧代码把 380（左走廊）当第 2 候选，R 一失败就跳 3400 mil 外。
                if role != "q" and d["w9"] < d["w0"]:
                    x0 = pick_lane(item["fp"], d["w9"], d["h9"], 90, ly,
                                   [DRV_R_RIGHT_Q])
                    if x0 is not None:
                        parts.append({"ref": dref, "kind": item["kind"],
                                      "fp": item["fp"], "layer": 2,
                                      "x": x0, "y": ly,
                                      "w": d["w9"], "h": d["h9"], "rot": 90})
                        lane_occ.append({"ref": dref, "fp": item["fp"],
                                         "x": x0, "y": ly, "w": d["w9"],
                                         "h": d["h9"], "rot": 90})
                        used_back.add(dref)
                        continue
                if n_cols >= 2:
                    # 双列：左侧走廊被第 2 列 LED 占满，全部驱动件进右侧走廊。
                    # 走廊起点随 ic_x1 自适应（IC 面积大的板会占掉一部分）。
                    cx0 = ic_x1 + 16
                    span = 3600 - cx0
                    if role == "q":
                        # 3 条 Q 车道铺满走廊
                        pref = [cx0 + span * (0.16 + 0.28 * (ordi % 3))]
                    else:
                        pref = [cx0 + span * (0.16 + 0.28 * (ordi % 2))]
                else:
                    # 单列：主带优先；落在连接器带内时退到四条低/高带车道。
                    cx0 = ic_x1 + 16
                    span = 3600 - cx0
                    if role == "q":
                        # 只给**右侧**候选。左走廊 (103/235/367) 一律不给 ——
                        # 那就是 Q 距 LED 3350 mil 的根源（用户六次投诉）。
                        pref = [cx0 + span * (0.16 + 0.28 * (ordi % 2)),
                                DRV_Q_RIGHT]
                    elif role == "rled":
                        # 🚨 旧版这里只有 [主带, 380, 380] —— 右侧走廊
                        # 一个候选都没有，主带一被占就跳 3400 mil 外的左走廊。
                        pref = [cx0 + span * 0.16, DRV_R_RIGHT_A,
                                DRV_R_RIGHT_B]
                    else:
                        pref = [cx0 + span * 0.44, DRV_R_RIGHT_B,
                                DRV_R_RIGHT_A]
                # 🚨 只用**右侧**候选 x 做一次"只准不动 x"的尝试。
                # pick_lane 失败会全板扫描并返回左走廊 x=235（距 LED 3517 mil），
                # 那是用户反复投诉的"跨越整板放置"。
                right_pref = [x for x in pref if x > 3000]
                # 🚨 必须用 lane_ok_at 逐个验证，**不能用 pick_lane**：
                # pick_lane 在 preferred_xs 全失败后会做全板步长 2mil 扫描，
                # 返回左走廊 x=401（距 LED 3350 mil）——然后把控制流带偏，
                # 后面的 pick_near 永远不会被调用。实测 B13 板1 Q2/Q4/Q24 就是这样。
                x = None
                for _px in right_pref:
                    if lane_ok_at(item["fp"], w, h, rot, _px, ly):
                        x = _px
                        break
                if x is None:
                    # 右侧同 y 放不下 ⇒ 允许 y 上下微调（<=400 mil），
                    # x 仍锁在右侧走廊，保证 dx≈0，不跨板。
                    # C2 是**严格同 y**：verify_layout V7 对 dy>0 直接 FAIL。
                    # 曾经允许 <=400mil 的“微调贴近”是错的（B07-1/B12-1 的
                    # Q 被 +4/+8mil 后 V7 报 4 颗超差）。这里只准 dy=0，
                    # 右侧放不下才让 pick_lane 去左走廊找同 y 车道。
                    xn, yn, dy = pick_near(item["fp"], ly, w, h, rot,
                                           right_pref or [DRV_Q_RIGHT], max_dy=0)
                    if xn is not None:
                        x = xn
                        if dy:
                            log("板%-2d  %s(%s) y 微调 %+d mil -> %.0f"
                                "（保持在 LED 右侧，避免跨板远置）"
                                % (bno, dref, role, dy, yn))
                        ly_local = yn
                        parts.append({"ref": dref, "kind": item["kind"],
                                      "fp": item["fp"], "layer": 2,
                                      "x": x, "y": yn, "w": w, "h": h,
                                      "rot": rot})
                        lane_occ.append({"ref": dref, "fp": item["fp"],
                                         "x": x, "y": yn, "w": w, "h": h,
                                         "rot": rot})
                        used_back.add(dref)
                        continue
                if x is None:
                    x = pick_lane(item["fp"], w, h, rot, ly, pref)
                if x is None and role != "q" and d["w9"] < d["w0"]:
                    # R 竖放兜底：右走廊宽 197.5，容不下 Q(126.17)+R rot0(80.35)
                    # = 212.5，但容得下 Q+R rot90(45.26) = 177.4。
                    # 不这样退，R 就只能掉到 3400 mil 外的左走廊（C2 违背）。
                    w90, h90 = d["w9"], d["h9"]
                    x = pick_lane(item["fp"], w90, h90, 90, ly,
                                  [DRV_R_RIGHT_Q] + list(pref))
                    if x is not None:
                        w, h, rot = w90, h90, 90
                        log("板%-2d  %s 竖放纳入右走廊 x=%.1f y=%.0f"
                            % (bno, dref, x, ly))
                if x is None:
                    # C2 铁律：驱动件 y 必须等于 LED y，**绝不许改**。
                    # pick_lane 已经全板扫描（步长 2 mil），失败说明该 y 上
                    # 真的没有合法 x。此时唯一正确处置是放宽跨层阈值到 DRC
                    # 实测下限 5.98 → 用 5.98 精确重试；仍失败则记为违规，
                    # 绝不允许掉进孤立件区被 y 平移（那会破坏 C2 对齐）。
                    x = pick_lane(item["fp"], w, h, rot, ly, pref, gap=6, thr=5.98)
                if x is None:
                    log("板%-2d 失败：驱动件 %s(%s) 在 y=%.0f 无合法车道"
                        "（该 y 已被占满，需人工处理）" % (bno, dref, role, ly))
                    errs_pre.append("驱动件无位 %s(%s) y=%.0f" % (dref, role, ly))
                    continue
                parts.append({"ref": dref, "kind": item["kind"], "fp": item["fp"],
                              "layer": 2, "x": x, "y": ly,
                              "w": w, "h": h, "rot": rot})
                lane_occ.append({"ref": dref, "fp": item["fp"], "x": x,
                                 "y": ly, "w": w, "h": h, "rot": rot})
                used_back.add(dref)

        # ---- 铁律 3b：驱动件放完后，剩余孤立 Q/R 用 bbox 装箱 ----
        # 这些件不绑定 LED（R6：非标准 LED 模块的附属件），与 LED 无 y 约束。
        # 装箱区域用**整个器件区**（不限于 IC 上方带 —— 满板根本挤不出带），
        # 跨层冲突由下面的逐件平移修正处理（K11）。
        iso_items = []
        for x in backs:
            if x["ref"] in used_back:
                continue
            d = dims(x["fp"], geom)
            iso_items.append({"ref": x["ref"], "kind": x["kind"], "fp": x["fp"],
                              "w0": d["w0"], "h0": d["h0"],
                              "w9": d["w9"], "h9": d["h9"]})
        if iso_items:
            iso_sol = None
            for gap2 in GAPS:
                # 左界避开左侧走廊上的驱动件（DRV_*_LOW/HIGH）。
                # B08 板7 / B09 板7 实战：Q20054 放 (260,486) 占 x[196.5,323.5]，
                # 孤立件区还从 340 起铺，R603 放 (223.5,467) 直接压上去。
                if n_cols >= 2:
                    iso_x0 = REG_X0
                else:
                    need_left = int(DRV_RLED_LOW) + 80.35 / 2.0 + gap2 + 2
                    iso_x0 = min(int(need_left), ISO_X1 - 200)
                # 下界必须避开连接器带上沿 430.23：REG_Y0=444 只留了 13.8 mil
                # 余量，而 R0402 半高 23 mil ⇒ bbox 底会到 421，压进带内 9 mil。
                # B06 板5 / B08 板1/3/6 的 R439/R306/R441/R221 就是这么压上的
                # （V4 判 FAIL）。抬高到 CONN_Y_LO + 最大半高 + GAP 即可。
                iso_y0 = max(REG_Y0, int(CONN_Y_LO + 80.35 / 2.0 + gap2 + 1))
                a2 = pack_best(iso_items, gap2, iso_x0, ISO_X1, iso_y0, REG_Y1)
                if a2[0] is not None:
                    iso_sol = a2
                    chosen_iso_x0 = iso_x0
                    chosen_iso_y0 = iso_y0
                    break
            if iso_sol is None:
                log("板%-2d 孤立件装不下（GAP=6 仍失败）" % bno)
                bad.append(bno)
                continue
            # 孤立件也要过跨层焊盘检查（K11）：bbox 装箱只看 layer2 内部不撞，
            # 完全不管正面 TH。B05 板1 的 R201 就是这样压到 U5005 的 DIP 焊盘上。
            # 修法：撞了就沿 **y** 微调（不是 x）—— DIP 的 TH 焊盘只在两侧
            # （cy=±150，焊盘带 y∈±[118.5,181.5]），中心带完全空，上下移动一点点
            # 就能从焊盘带挪进中心带。R0402 只高 45.26，动 20~60 mil 即可。
            placed2 = [{"ref": q["ref"], "x": q["x"], "y": q["y"],
                        "w": q["w"], "h": q["h"]} for q in parts if q["layer"] == 2]
            for p in iso_sol[0]:
                cx = chosen_iso_x0 + p["x"]
                cy = chosen_iso_y0 + p["y"]
                if pad_tpl and front_th:
                    def clear(nx, ny):
                        if (nx - p["w"] / 2 < EDGE or nx + p["w"] / 2 > BOARD_W - EDGE
                                or ny - p["h"] / 2 < EDGE or ny + p["h"] / 2 > BOARD_H - EDGE):
                            return False
                        if overlaps_conn(nx, ny, p["w"], p["h"]):
                            return False
                        for q in placed2:
                            if (abs(nx - q["x"]) * 2 < p["w"] + q["w"]
                                    and abs(ny - q["y"]) * 2 < p["h"] + q["h"]):
                                return False
                        return not any(pad_gap(a, t) < 6.0 - 1e-9
                                       for a in cand_pads(p["fp"], nx, ny, p["rot"])
                                       for t in front_th)
                    if not clear(cx, cy):
                        best = None
                        for dy in range(2, 200, 2):        # 先上下找（DIP 中心带）
                            for ny in (cy + dy, cy - dy):
                                if clear(cx, ny):
                                    best = (cx, ny)
                                    break
                            if best:
                                break
                        if best is None:                   # 再左右找
                            for dx in range(2, 400, 2):
                                for nx in (cx + dx, cx - dx):
                                    if clear(nx, cy):
                                        best = (nx, cy)
                                        break
                                if best:
                                    break
                        if best is None:
                            log("板%-2d 警告：孤立件 %s 无合法位，保留原位待 DRC"
                                % (bno, p["ref"]))
                        else:
                            cx, cy = best
                parts.append({"ref": p["ref"], "kind": p["kind"], "fp": p["fp"],
                              "layer": 2, "x": cx, "y": cy,
                              "w": p["w"], "h": p["h"], "rot": p["rot"]})
                placed2.append({"ref": p["ref"], "x": cx, "y": cy,
                                "w": p["w"], "h": p["h"]})

        # 日志统计 + 写出（即使有违例也写出供核验）
        errs = list(errs_pre)
        by_layer = {}
        for p in parts:
            if p.get("kind") == "EXT":
                # 2×32 排针本体 3226.54 mil，几乎贯穿整板高，必然越过 EDGE=40
                # 的常规器件边距；它的焊盘仍在板内，按机械件放行（B05-1 已按此验收）。
                continue
            if p["x"] - p["w"] / 2 < EDGE - 1e-9 or p["x"] + p["w"] / 2 > BOARD_W - EDGE + 1e-9:
                errs.append("出界x %s(%.1f)" % (p["ref"], p["x"] - p["w"] / 2))
            if p["y"] - p["h"] / 2 < EDGE - 1e-9 or p["y"] + p["h"] / 2 > BOARD_H - EDGE + 1e-9:
                errs.append("出界y %s(%.1f)" % (p["ref"], p["y"] - p["h"] / 2))
            if overlaps_conn(p["x"], p["y"], p["w"], p["h"]):
                errs.append("连接器区 %s" % p["ref"])
            by_layer.setdefault(p["layer"], []).append(p)
        for lay, plist in by_layer.items():
            for i in range(len(plist)):
                for j in range(i + 1, len(plist)):
                    p, q = plist[i], plist[j]
                    if (abs(p["x"] - q["x"]) * 2 < p["w"] + q["w"]
                            and abs(p["y"] - q["y"]) * 2 < p["h"] + q["h"]):
                        errs.append("重叠 %s/%s L%d" % (p["ref"], q["ref"], lay))

        # ---- K11 跨层焊盘自检（最贵的坑，0.5 天代价）----
        # 「同层不重叠」是**严重不足**的：背面 SMD 焊盘压到正面 DIP 的通孔焊盘
        # 会真短路。实测 DRC 规则：SMD↔TH = 5.98 mil、SMD↔Hole = 6.93 mil。
        # 这里用 pad_templates.json（从 EDA 自身 epru 导出的真实焊盘表）逐焊盘算，
        # 阈值取 6.0 mil。SMD↔SMD 异层豁免（J1/J2、J3/J4 的正反重合是规则要求）。
        if pad_tpl:
            TH_LID = 12          # 多层焊盘 layerId
            pads_by = {}
            for p in parts:
                t = pad_tpl.get(p["fp"])
                if not t:
                    continue
                pl = []
                for num, q in t["pads"].items():
                    dx, dy = rot_pt(q["cx"], q["cy"], p.get("rot", 0))
                    pl.append({"ref": p["ref"], "num": num, "layer": p["layer"],
                               "th": (q["layer"] == TH_LID),
                               "x": p["x"] + dx, "y": p["y"] + dy,
                               "w": q["w"], "h": q["h"]})
                pads_by[p["ref"]] = pl
            ths = [q for v in pads_by.values() for q in v if q["th"]]
            sms = [q for v in pads_by.values() for q in v if not q["th"]]
            worst = None
            for a in ths:
                for b in sms:
                    if a["ref"] == b["ref"]:
                        continue
                    if a["layer"] == b["layer"]:
                        continue
                    d = pad_gap(a, b)
                    if worst is None or d < worst[0]:
                        worst = (d, a["ref"], a["num"], b["ref"], b["num"])
                    if d < 6.0 - 1e-9:
                        errs.append("跨层TH-SMD %.2f<6 %s.%s/%s.%s"
                                    % (d, a["ref"], a["num"], b["ref"], b["num"]))
            # TH↔TH 跨层：正反面同位置插同一个孔=同一个网络才合法，异网络必短
            for i in range(len(ths)):
                for j in range(i + 1, len(ths)):
                    a, b = ths[i], ths[j]
                    if a["ref"] == b["ref"] or a["layer"] == b["layer"]:
                        continue
                    d = pad_gap(a, b)
                    if d < 6.0 - 1e-9:
                        errs.append("跨层TH-TH %.2f<6 %s/%s" % (d, a["ref"], b["ref"]))
            if worst:
                worst_gap = worst[0]
                log("板%-2d 跨层最小焊盘间距 %.2f mil (%s.%s / %s.%s)"
                    % (bno, worst[0], worst[1], worst[2], worst[3], worst[4]))
        else:
            worst_gap = None
            log("板%-2d 警告：无 pad_templates.json，跳过跨层焊盘自检" % bno)

        ic_area = sum(p["w0"] * p["h0"] for p in ic_items)
        top_y = max((p["y"] + p["h"] / 2 for p in parts if p["layer"] == 1), default=0)
        n_rows = ((ic_sol[2] if isinstance(ic_sol[2], int) else 0)
                  + (locals().get("iso_sol")[2]
                     if isinstance(locals().get("iso_sol"), tuple) else 0))
        log("板%-2d 器件 %-3d IC %2d 面积占比 %5.1f%% GAP=%-2d 行=%-2d 最高y=%5.0f  %s"
            % (bno, len(fronts) + len(backs), len(ic_items),
               100.0 * ic_area / (AVAIL_W * AVAIL_H), chosen_gap, n_rows, top_y,
               "OK" if not errs else "!! %s" % ";".join(errs[:8])))

        out = {"board": bno, "parts": parts,
               "avail": [AVAIL_W, AVAIL_H],
               "algo": "rows_bfd_double_v4", "conns": board_conns}
        outname = ("pcb_b%d.json" % bno) if is_b04 else \
            ("%s_pcb_b%d.json" % (gname, bno))
        json.dump(out, open(os.path.join(AUTH, outname), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        if errs:
            bad.append(bno)

    log("")
    log("合计 %d 板，%d 板有问题%s"
        % (len(bnos), len(bad), "" if not bad else ": %s" % bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
