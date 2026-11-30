#!/usr/bin/env python3
"""主控独立校验器 —— 只读 pcb_bN.json，不 import 装箱代码。

设计原则（为什么单独写）：
  子代理的装箱器两次自报 PASS 都是假的：
    第一次漏了跨层 TH<->SMD（17 处真短路）
    第二次 w/h 与 rot 语义混了（U64 rot=90 报 w=406 实际占 1008）
  两次都是"用自己算的几何"自洽通过。本脚本用最笨最直白的算法重算一遍，
  任何一处不满足就 FAIL，不复用任何装箱/几何库。

w/h 约定：pcb_bN.json 的 w/h 是**旋转后的实际占位尺寸**（已按 rot 交换过）。
  所以 bbox = x±w/2, y±h/2，**不再判断 rot**。

  ⚠ 2026-11-29 教训：我最初以为 w/h 是"本地尺寸、需按 rot 交换"，据此判定
  板1 U64 越界并让子代理改代码。实际查证：
    geom_real.json 里 U64 封装 PDIP-20_L25.4 → w0/h0=(1007.46, 405.12)，
                                              w90/h90=(405.12, 1007.46)
    layout 输出   U64 w=406 h=1008 rot=90  ← 正是 w90/h90
  子代理是对的，是我的校验器重复旋转造成假阳性。**约定以本文件的 x±w/2 为准。**

用法：
  python -I reconcile/verify_layout.py --board 1
  python -I reconcile/verify_layout.py --all
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")

# 真实焊盘表（从 EDA 的 epru 逐封装提取，58 种）——V8 跨层检查用
_pt = os.path.join(AUTH, "pad_templates.json")
PAD_TPL = json.load(open(_pt, encoding="utf-8")) if os.path.exists(_pt) else {}

BW, BH, EDGE = 3937, 3228, 40
CONN_RECTS = [
    # (x0, y0, x1, y1) 连接器本体占位（实测 bbox，含外壳）
    (465.05, 2797.77, 3470.95, 3188.23),   # J1/J2 顶
    (465.05, 39.77, 3470.95, 430.23),      # J3/J4 底
]
LED_X_MIN = 3607.0
LED_PITCH = 122.0
LED_Y0 = 120.0


def rect(p):
    """最直白的矩形：不判断 rot，直接 x±w/2。"""
    return (p["x"] - p["w"] / 2.0, p["y"] - p["h"] / 2.0,
            p["x"] + p["w"] / 2.0, p["y"] + p["h"] / 2.0)


def overlap(a, b, eps=1e-6):
    return (a[0] < b[2] - eps and b[0] < a[2] - eps and
            a[1] < b[3] - eps and b[1] < a[3] - eps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--group", default="B04",
                    help="组前缀；B04 用 pcb_bN.json，其余用 <组>_pcb_bN.json")
    a = ap.parse_args()

    grp = a.group.upper()
    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    gname = grp if grp.startswith("B04") else \
        next((k for k in sp if k.upper().startswith(grp)), None)
    if not gname:
        print("未知组 %s" % a.group)
        return 2
    is_b04 = gname.startswith("B04")
    build = json.load(open(os.path.join(AUTH, "B04_build.json" if is_b04
                                        else "%s_build.json" % gname),
                           encoding="utf-8"))
    roles = json.load(open(os.path.join(AUTH, "ledroles.json" if is_b04
                                        else "%s_ledroles.json" % gname),
                           encoding="utf-8"))
    n = len(build["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]
    print("组 %s  %d 板" % (gname, n))

    total_bad = 0
    for bno in bnos:
        path = os.path.join(AUTH, ("pcb_b%d.json" % bno) if is_b04
                            else ("%s_pcb_b%d.json" % (gname, bno)))
        if not os.path.exists(path):
            print("板%-2d !! 缺文件 %s" % (bno, path))
            total_bad += 1
            continue
        lay = json.load(open(path, encoding="utf-8"))
        ps = lay["parts"]
        bd = build["boards"][bno - 1]
        kind = {x["ref"]: x["kind"] for x in bd["front"] + bd["back"]}
        # 外部 2x32 排针不属于 front/back，单独登记；V3 允许它压到板边
        for e in (bd.get('ext_conns') or []):
            kind[e['ref']] = 'EXT'
        errs = []

        # --- V0: w/h 必须与封装真实 geom 的 rot 后尺寸一致 ---
        geom = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))
        wh_bad = []
        for p in ps:
            g = geom.get(p.get("fp"))
            if not g:
                continue
            key = "90" if p["rot"] % 180 == 90 else "0"
            gw = g.get("w" + key)
            gh = g.get("h" + key)
            if gw is None or gh is None:
                continue
            if abs(gw - p["w"]) > 2.0 or abs(gh - p["h"]) > 2.0:
                wh_bad.append((p["ref"], p["rot"],
                               (round(p["w"], 1), round(p["h"], 1)),
                               (round(gw, 1), round(gh, 1))))
        if wh_bad:
            errs.append("V0 w/h 与封装 rot 后尺寸不符 %d 件: %s"
                        % (len(wh_bad), wh_bad[:5]))

        # --- V1: 器件集合 = front + back，零重复零遗漏 ---
        got = [p["ref"] for p in ps]
        want = set(kind)
        if len(got) != len(set(got)):
            errs.append("V1 重复位号 %s" % [r for r in set(got) if got.count(r) > 1][:8])
        if set(got) != want:
            errs.append("V1 集合不符 多=%s 缺=%s"
                        % (sorted(set(got) - want)[:8], sorted(want - set(got))[:8]))

        # --- V2: 同层零重叠 / 异层不检查本体（焊盘另算）---
        same = []
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                if ps[i]["layer"] != ps[j]["layer"]:
                    continue
                if overlap(rect(ps[i]), rect(ps[j])):
                    same.append((ps[i]["ref"], ps[j]["ref"]))
        if same:
            errs.append("V2 同层重叠 %d 处: %s" % (len(same), same[:6]))

        # --- V3: 全部在板框内 ---
        oob = []
        for p in ps:
            r = rect(p)
            # 2x32 排针本体长 3226.54mil，必须贴板边；判据改用真实板框 0..BW/BH，
            # 但仍要求焊盘包络在框内（B04R 已验证同款摆法）。
            if kind.get(p["ref"]) == 'EXT':
                if r[0] < 0 or r[2] > BW or r[1] < 0 or r[3] > 3228.3465:
                    oob.append((p["ref"], [round(v, 1) for v in r]))
                continue
            if r[0] < EDGE - 1e-6 or r[2] > BW - EDGE + 1e-6 or \
               r[1] < EDGE - 1e-6 or r[3] > BH - EDGE + 1e-6:
                oob.append((p["ref"], [round(v, 1) for v in r]))
        if oob:
            errs.append("V3 越界 %d 件: %s" % (len(oob), oob[:4]))

        # --- V4: 除连接器外不得压进连接器占位 ---
        # 端板“单面两排 30p”会把两个连接器同层错位，必须按 conns 实际坐标
        # 逐件算占位，不能再只用两条静态带。
        conns = lay.get('conns') or {}
        conn_rects = []
        for xy in conns.values():
            x, y = xy[0], xy[1]
            conn_rects.append((x - 1502.953, y - 195.234,
                               x + 1502.953, y + 195.234))
        bad_conn = []
        for p in ps:
            if kind.get(p["ref"]) == 'EXT':
                continue
            r = rect(p)
            for c in conn_rects:
                if overlap(r, c):
                    bad_conn.append((p["ref"], p["layer"]))
                    break
        if bad_conn:
            errs.append("V4 压连接器 %d 件: %s" % (len(bad_conn), bad_conn[:4]))

        # --- V5: 正面只有 IC/LED，背面只有 Q/R ---
        face = []
        for p in ps:
            k = kind.get(p["ref"])
            if k in ("IC", "LED") and p["layer"] != 1:
                face.append((p["ref"], k, p["layer"]))
            if k in ("Q", "R") and p["layer"] != 2:
                face.append((p["ref"], k, p["layer"]))
        if face:
            errs.append("V5 安放面错 %d 件: %s" % (len(face), face[:6]))

        # --- V8: 跨层焊盘间距 >= 6 mil（K11 独立复核）---
        # 这一段**不复用 pcb_layout3 的任何函数**：焊盘表直接读
        # pad_templates.json（EDA 导出的实测值），几何自己做。
        # 判据：背面 SMD ↔ 正面 TH、正面 SMD ↔ 背面 TH 都要 >=6.0。
        # 同层由 V2 管；异层 SMD↔SMD 豁免（J1/J2、J3/J4 的正反重合是 B3 要求）。
        if PAD_TPL:
            def _rot(dx, dy, deg):
                if not deg:
                    return dx, dy
                r = math.radians(deg)
                c, s = math.cos(r), math.sin(r)
                return dx * c - dy * s, dx * s + dy * c

            def _gap(a, b):
                gx = max(0.0, abs(a[0] - b[0]) - (a[2] + b[2]) / 2.0)
                gy = max(0.0, abs(a[1] - b[1]) - (a[3] + b[3]) / 2.0)
                return math.hypot(gx, gy)

            thp, smdp = [], []
            no_tpl = set()
            for p in ps:
                t = PAD_TPL.get(p.get("fp"))
                if not t:
                    no_tpl.add(p["ref"])
                    continue
                for num, q in t["pads"].items():
                    dx, dy = _rot(q["cx"], q["cy"], p["rot"])
                    rec = (p["x"] + dx, p["y"] + dy, q["w"], q["h"],
                           p["ref"], p["layer"], num)
                    (thp if q["layer"] == 12 else smdp).append(rec)
            cross_bad = []
            worst = None
            for a in thp:
                for b in smdp:
                    if a[4] == b[4] or a[5] == b[5]:
                        continue
                    d = _gap(a, b)
                    if worst is None or d < worst[0]:
                        worst = (d, a[4], a[6], b[4], b[6])
                    if d < 6.0 - 1e-9:
                        cross_bad.append((round(d, 2), a[4], a[6], b[4], b[6]))
            if cross_bad:
                errs.append("V8 跨层焊盘 <6mil %d 处: %s"
                            % (len(cross_bad), cross_bad[:5]))
            if no_tpl:
                errs.append("V8 缺焊盘模板 %d 件: %s"
                            % (len(no_tpl), sorted(no_tpl)[:5]))
            if worst:
                print("     V8 跨层最小焊盘间距 %.2f mil (%s.%s / %s.%s)"
                      % worst)

        # --- V6: LED 靠右（C2），允许 C2 明文许可的第 2 列 ---
        # C2 原文：「所有 LED 放在每张 PCB 板的最右侧…一列放不下再向左侧
        # 起第二列，仍靠右优先」。所以合法形态只有两种：
        #   单列：全部 x == 最右列中心（3752）
        #   双列：一列在 3752，另一列在其左侧（装箱器用 x=185），两列各自
        #         保持 rot=0、节距 122，且第 2 列相对第 1 列错开半节距 61。
        # 原来只判「x 唯一」会把双列板（B05b4/B07b4/B10b1）全判 FAIL。
        leds = [p for p in ps if kind.get(p["ref"]) == "LED"]
        if leds:
            rot = sorted({p["rot"] for p in leds})
            if rot != [0]:
                errs.append("V6 LED rot 非全 0: %s" % rot)
            cols = {}
            for p in leds:
                cols.setdefault(round(p["x"], 2), []).append(p)
            xs = sorted(cols)
            if len(xs) > 2:
                errs.append("V6 LED 列数 %d > 2（C2 最多两列）: %s" % (len(xs), xs))
            if not xs or max(xs) < LED_X_MIN:
                errs.append("V6 最右 LED 列不在板右侧: %s" % xs)
            # 每列内部必须严格等节距
            for cx in xs:
                cy = sorted(round(p["y"], 3) for p in cols[cx])
                if len(cy) > 1:
                    d = {round(cy[i + 1] - cy[i], 3) for i in range(len(cy) - 1)}
                    if d != {round(LED_PITCH, 3)}:
                        errs.append("V6 列 x=%.0f 节距不是 %d: %s"
                                    % (cx, LED_PITCH, sorted(d)))
                if cy and cy[0] < LED_Y0 - 1e-6:
                    errs.append("V6 列 x=%.0f 起点 %.1f 低于下限 %.1f"
                                % (cx, cy[0], LED_Y0))
            # 双列必须错开半节距，否则同 y 的两颗驱动件会撞同一车道
            if len(xs) == 2:
                lo = min(round(p["y"], 3) for p in cols[xs[0]])
                hi = min(round(p["y"], 3) for p in cols[xs[1]])
                if abs(abs(hi - lo) - LED_PITCH / 2.0) > 1.0:
                    errs.append("V6 双列 y 起点未错开半节距: %.1f vs %.1f"
                                % (lo, hi))
            top = max(p["y"] + p["h"] / 2.0 for p in leds)
            if top > BH - EDGE + 1e-6:
                errs.append("V6 LED 顶颗出板 %.1f > %d" % (top, BH - EDGE))

        # --- V7: 驱动件 y == 其 LED 的 y ---
        ro = roles.get(str(bno), {})
        pos = {p["ref"]: p for p in ps}
        dy_bad = []
        checked = 0
        for anchor, r in ro.items():
            led = pos.get(anchor)
            if not led:
                continue
            for key in ("q", "rled", "rbase"):
                ref = r.get(key)
                d = pos.get(ref)
                if not d:
                    continue
                checked += 1
                if abs(d["y"] - led["y"]) > 1e-6:
                    dy_bad.append((ref, round(d["y"], 1), round(led["y"], 1)))
                if d["layer"] != 2:
                    dy_bad.append((ref, "layer", d["layer"]))
        if dy_bad:
            errs.append("V7 驱动件 y/层 不符 %d 处: %s" % (len(dy_bad), dy_bad[:6]))

        # --- V9: C2 驱动件必须贴近其 LED（K36 防回退）---
        # 用户第三次指出「LED 附属电阻和三极管放那么远」——历史 bug 是把 345/2116
        # 个驱动件扔到 x<700，离 LED 3000~3500 mil。这里是**回归防线**：
        # 单列板远置率必须 <= 5%（当前实测 1.1%）；
        # 双列板第 2 列 LED 在 x=185、驱动件在右侧是结构性冲突，不在此判据内。
        ncol = len(set(p.get("col", 0) for p in ps if p["ref"].startswith("LED")))
        if ncol <= 1 and checked:
            far = []
            for anchor, r in ro.items():
                led = pos.get(anchor)
                if not led or led.get("col", 0) != 0:
                    continue
                for key in ("q", "rled", "rbase"):
                    ref = r.get(key)
                    d = pos.get(ref)
                    if not d:
                        continue
                    if abs(d["x"] - led["x"]) > 1000.0:
                        far.append((ref, round(d["x"], 0), round(led["x"], 0)))
            rate = 100.0 * len(far) / max(checked, 1)
            if rate > 5.0:
                errs.append("V9 驱动件离 LED 过远 %d/%d = %.1f%% (>5%%)，"
                            "疑似 K36 排序 bug 回退: %s"
                            % (len(far), checked, rate, far[:5]))

        if errs:
            total_bad += 1
            print("板%-2d FAIL" % bno)
            for e in errs:
                print("   " + e)
        else:
            print("板%-2d PASS  件=%d  LED=%d  驱动件校验=%d"
                  % (bno, len(ps), len(leds), checked))

    print()
    print("总计 %d 板，%d 板 FAIL" % (len(list(bnos)), total_bad))
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
