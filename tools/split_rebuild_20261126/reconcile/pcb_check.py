#!/usr/bin/env python3
"""独立校验 pcb_bN.json（离线，不碰 EDA）。

用法：
  python -I reconcile/pcb_check.py --all
  python -I reconcile/pcb_check.py --board 1
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")

BOARD_W = 3937
BOARD_H = 3228
EDGE = 40
LED_X_MIN, LED_X_MAX = 3607, 3897
LED_Y0 = 120
LED_PITCH = 122
LED_CAP = 25
CONN_BANDS = [(466, 3471, 2798, 3188), (466, 3471, 40, 428)]

# 第6条显式豁免清单：以下 LED 在输入 ledroles.json 中没有驱动模块条目，
# 其背面件在 B04_build.json 里也标注为孤立件（anchor_led=None），无三件套可验。
# 这是白名单而非静默兜底：新增 LED 若缺 ledroles 条目会直接 FAIL。
# 经主控裁决，不补 ledroles.json（那是已验收通过的上游输入数据）。
ROLE_EXEMPT = {
    (1, "LED43"),
    (3, "LED40"),
    (4, "LED23"),
    (5, "LED48"),
    (7, "LED46"),
    (8, "LED51"),
    (9, "LED49"),
}


def check_board(n, build, roles_all, geom):
    errs = []
    bd = build["boards"][n - 1]
    path = os.path.join(AUTH, "pcb_b%d.json" % n)
    if not os.path.exists(path):
        return ["板%d: 缺少 %s" % (n, path)]
    d = json.load(open(path, encoding="utf-8"))
    parts = d["parts"]
    roles = roles_all.get(str(n), {})

    # 1) 器件总数 = front + back，零重复零遗漏
    expected = [x["ref"] for x in bd["front"]] + [x["ref"] for x in bd["back"]]
    got = [p["ref"] for p in parts]
    if len(got) != len(expected) or set(got) != set(expected):
        errs.append("1) 器件集合不符: 期望%d 实际%d 缺失%s 多余%s" % (
            len(expected), len(got),
            sorted(set(expected) - set(got))[:8], sorted(set(got) - set(expected))[:8]))
    if len(got) != len(set(got)):
        dup = [r for r in set(got) if got.count(r) > 1]
        errs.append("1) 重复位号: %s" % dup[:8])

    byref = {p["ref"]: p for p in parts}

    # 7) front 里没有 Q/R；back 里没有 IC/LED（按 build 数组检查）
    for x in bd["front"]:
        if x["kind"] in ("Q", "R"):
            errs.append("7) front 出现 %s %s" % (x["kind"], x["ref"]))
    for x in bd["back"]:
        if x["kind"] in ("IC", "LED"):
            errs.append("7) back 出现 %s %s" % (x["kind"], x["ref"]))

    # 实际输出层核对：IC/LED 必须 layer=1，Q/R 必须 layer=2
    for p in parts:
        want = 1 if p["kind"] in ("IC", "LED") else 2
        if p["layer"] != want:
            errs.append("7) %s kind=%s 却在 layer=%d" % (p["ref"], p["kind"], p["layer"]))

    # 2) 同层两两 bbox 零重叠（用 w/h 和 rot 算实际占位矩形）
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            a, b = parts[i], parts[j]
            if a["layer"] != b["layer"]:
                continue
            if (abs(a["x"] - b["x"]) * 2 < a["w"] + b["w"]
                    and abs(a["y"] - b["y"]) * 2 < a["h"] + b["h"]):
                errs.append("2) 同层重叠 L%d %s(%s) / %s(%s)" % (
                    a["layer"], a["ref"], (a["w"], a["h"]),
                    b["ref"], (b["w"], b["h"])))

    # 3) 所有器件在板框内
    for p in parts:
        if p["x"] - p["w"] / 2 < EDGE - 1e-6 or p["x"] + p["w"] / 2 > BOARD_W - EDGE + 1e-6:
            errs.append("3) 出界x %s: x=%.1f w=%d 左=%.1f 右=%.1f" % (
                p["ref"], p["x"], p["w"], p["x"] - p["w"] / 2,
                p["x"] + p["w"] / 2))
        if p["y"] - p["h"] / 2 < EDGE - 1e-6 or p["y"] + p["h"] / 2 > BOARD_H - EDGE + 1e-6:
            errs.append("3) 出界y %s: y=%.1f h=%d 下=%.1f 上=%.1f" % (
                p["ref"], p["y"], p["h"], p["y"] - p["h"] / 2,
                p["y"] + p["h"] / 2))

    # 4) 除连接器外，无器件落在连接器占位矩形内
    for p in parts:
        x0, x1 = p["x"] - p["w"] / 2, p["x"] + p["w"] / 2
        y0, y1 = p["y"] - p["h"] / 2, p["y"] + p["h"] / 2
        for cx0, cx1, cy0, cy1 in CONN_BANDS:
            if x0 < cx1 - 1e-6 and x1 > cx0 + 1e-6 and y0 < cy1 - 1e-6 and y1 > cy0 + 1e-6:
                errs.append("4) 压连接器 %s: bbox x[%.1f,%.1f] y[%.1f,%.1f] vs x[%d,%d] y[%d,%d]" % (
                    p["ref"], x0, x1, y0, y1, cx0, cx1, cy0, cy1))
                break

    # 5) 所有 LED：x>3607、rot=0、y 严格等于 120+(k-1)*122、相邻差 122
    leds = [x["ref"] for x in bd["front"] if x["kind"] == "LED"]
    leds_out = [p for p in parts if p["kind"] == "LED"]
    if len(leds_out) != len(leds):
        errs.append("5) LED 数量不符: build=%d 输出=%d" % (len(leds), len(leds_out)))
    for k, ref in enumerate(leds, 1):
        p = byref.get(ref)
        if p is None:
            continue
        want_y = LED_Y0 + (k - 1) * LED_PITCH
        if p["x"] <= LED_X_MIN:
            errs.append("5) %s x=%.1f <= %d" % (ref, p["x"], LED_X_MIN))
        if p["x"] + p["w"] / 2 > LED_X_MAX + 1e-6:
            errs.append("5) %s 右缘 %.1f > %d" % (ref, p["x"] + p["w"] / 2, LED_X_MAX))
        if p["rot"] != 0:
            errs.append("5) %s rot=%d != 0" % (ref, p["rot"]))
        if abs(p["y"] - want_y) > 1e-6:
            errs.append("5) %s y=%.1f != %d" % (ref, p["y"], want_y))
    ys = sorted(p["y"] for p in leds_out)
    for i in range(1, len(ys)):
        if abs((ys[i] - ys[i - 1]) - LED_PITCH) > 1e-6:
            errs.append("5) 相邻 LED y 差=%.1f != %d (index %d)" % (
                ys[i] - ys[i - 1], LED_PITCH, i))

    # 6) 每个 LED 的 q/rled/rbase 在 layer=2 且 y 与 LED 完全相等
    for ref in leds:
        info = roles.get(ref)
        if info is None:
            if (n, ref) not in ROLE_EXEMPT:
                errs.append("6) ledroles 缺 %s 且不在显式豁免清单 (板%d)" % (ref, n))
                continue
            # 显式豁免的 7 个 LED：断言不存在指向它的 anchor 驱动件（等价判据）
            for x in bd["back"]:
                if x.get("anchor_led") == ref:
                    errs.append("6) 豁免项 %s 的 back 仍有 anchor_led 驱动件 %s" % (ref, x["ref"]))
            continue
        led = byref.get(ref)
        if led is None:
            continue
        for role in ("q", "rled", "rbase"):
            dref = info.get(role)
            if not dref:
                errs.append("6) %s 缺少 %s 位号" % (ref, role))
                continue
            p = byref.get(dref)
            if p is None:
                errs.append("6) %s 的 %s=%s 未输出" % (ref, role, dref))
                continue
            if p["layer"] != 2:
                errs.append("6) %s 的 %s=%s layer=%d != 2" % (ref, role, dref, p["layer"]))
            if abs(p["y"] - led["y"]) > 1e-6:
                errs.append("6) %s y=%.1f != %s y=%.1f (%s=%s)" % (
                    dref, p["y"], ref, led["y"], role, dref))

    # 8) 连接器约束
    conns = d.get("conns", {})
    for name in ("J1", "J2", "J3", "J4"):
        if name not in conns:
            errs.append("8) 缺连接器 %s" % name)
    if all(k in conns for k in ("J1", "J2", "J3", "J4")):
        j1, j2, j3, j4 = (conns[k] for k in ("J1", "J2", "J3", "J4"))
        if j1[:2] != j2[:2]:
            errs.append("8) J1/J2 坐标不同: %s vs %s" % (j1, j2))
        if j3[:2] != j4[:2]:
            errs.append("8) J3/J4 坐标不同: %s vs %s" % (j3, j4))
        if j1[2] == j2[2]:
            errs.append("8) J1/J2 同层")
        if j3[2] == j4[2]:
            errs.append("8) J3/J4 同层")
        if j1[1] + j3[1] != BOARD_H:
            errs.append("8) y_top+y_bot=%d != %d" % (j1[1] + j3[1], BOARD_H))
        if j1 != [1968, 2993, 1] or j2 != [1968, 2993, 2] or j3 != [1968, 235, 1] or j4 != [1968, 235, 2]:
            errs.append("8) 连接器坐标/层不符合写死值")
    if d.get("algo") != "rows_bfd_double_v4":
        errs.append("格式: algo=%r 不符" % d.get("algo"))
    if d.get("avail") != [3551, 2338]:
        errs.append("格式: avail=%r 不符" % d.get("avail"))
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    roles = json.load(open(os.path.join(AUTH, "ledroles.json"), encoding="utf-8"))
    geom = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))
    bnos = range(1, len(build["boards"]) + 1) if (a.all or a.board == 0) else [a.board]
    total = 0
    for n in bnos:
        errs = check_board(n, build, roles, geom)
        if errs:
            total += len(errs)
            print("板%-2d FAIL (%d 条)" % (n, len(errs)))
            for e in errs[:30]:
                print("   " + e)
            if len(errs) > 30:
                print("   ... 另有 %d 条" % (len(errs) - 30))
        else:
            print("板%-2d PASS" % n)
    print("总计 %d 板，%d 条违例 —— %s" % (len(bnos), total, "全 PASS" if total == 0 else "FAIL"))
    sys.stdout.flush()
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
