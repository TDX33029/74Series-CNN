#!/usr/bin/env python3
"""板1 试点：跨层焊盘安全装箱（正面 IC 限右界 + 背面驱动走廊）。

只处理板1；不碰 EDA。读取真实 PCB 模板 pcb_b1_before.json 的焊盘相对偏移
（offset = pin - bbox 中心），逐焊盘验证跨层 TH<->SMD / TH<->TH 边到边 >=6mil；
SMD<->SMD 异层豁免（J1/J2、J3/J4 因此合法）。

布局策略（主控锁定）：
  正面 IC 限 x<=IC_RIGHT=3020，右侧 [3020,3591] 是无 TH 焊盘走廊；
  背面驱动件放走廊 3 列：Q 奇偶交错 3300/3440，rled/rbase 共用 3080；
  低处 LED 驱动件走左侧无 IC 的空白带（y<444），y 仍严格等于 LED y。

用法： python -I reconcile/pcb_layout4.py
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
HERE = os.path.dirname(os.path.abspath(__file__))

BOARD_W, BOARD_H, EDGE = 3937, 3228, 40
AVAIL_W, AVAIL_H = 3551, 2338
REG_Y0, REG_Y1 = 444, 2782
IC_RIGHT = 3020
CONN_BANDS = [(466, 3471, 2798, 3188), (466, 3471, 40, 428)]
# B3：y_top + y_bot 必须等于真实板高 3228.3465 mil（82mm），不是整数 3228。
# 原来写 235 使和为 3228.0，差 0.3465 mil，叠板咬合会偏。
_J_T = 2993
_J_B = 82.0 * 39.3700787 - _J_T          # 235.3465
CONNS = {"J1": [1968, _J_T, 1], "J2": [1968, _J_T, 2],
         "J3": [1968, _J_B, 1], "J4": [1968, _J_B, 2]}
LED_Y0, LED_PITCH = 120, 122
LED_X = 3752.0
SAFE = 6.0

spec = importlib.util.spec_from_file_location("pl3", os.path.join(HERE, "pcb_layout3.py"))
pl3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pl3)


def log(s):
    print(s, flush=True)


def load_pad_templates():
    d = json.load(open(os.path.join(AUTH, "pcb_b1_before.json"), encoding="utf-8"))
    thset = {(round(p["x"], 2), round(p["y"], 2)) for p in d["allPads"] if p["layer"] == 12}
    tmpl = {}
    for c in d["comps"]:
        bcx = (c["bbox"]["minX"] + c["bbox"]["maxX"]) / 2.0
        bcy = (c["bbox"]["minY"] + c["bbox"]["maxY"]) / 2.0
        pins = []
        for p in c["pins"]:
            th = (round(p["x"], 2), round(p["y"], 2)) in thset
            pins.append({"dx": p["x"] - bcx, "dy": p["y"] - bcy,
                         "shape": p["pad"][0], "w": float(p["pad"][1]),
                         "h": float(p["pad"][2]), "th": th, "num": p["n"]})
        tmpl[c["des"]] = {"rot": c["rot"], "pins": pins}
    return tmpl


def rotate(dx, dy, rot):
    r = math.radians(rot)
    return dx * math.cos(r) - dy * math.sin(r), dx * math.sin(r) + dy * math.cos(r)


def pad_rects(ref, cx, cy, new_rot, tmpl):
    t = tmpl[ref]
    out = []
    for p in t["pins"]:
        lx, ly = rotate(p["dx"], p["dy"], -t["rot"])
        dx, dy = rotate(lx, ly, new_rot)
        swap = (t["rot"] % 180) != (new_rot % 180)
        w, h = (p["h"], p["w"]) if swap else (p["w"], p["h"])
        out.append({"ref": ref, "num": p["num"], "th": p["th"],
                    "shape": p["shape"], "x": cx + dx, "y": cy + dy,
                    "w": w, "h": h})
    return out


def pad_dist(a, b):
    dx = max(0.0, abs(a["x"] - b["x"]) - (a["w"] + b["w"]) / 2.0)
    dy = max(0.0, abs(a["y"] - b["y"]) - (a["h"] + b["h"]) / 2.0)
    return math.hypot(dx, dy)


def bbox_overlap(a, b):
    return (abs(a["x"] - b["x"]) * 2 < a["w"] + b["w"]
            and abs(a["y"] - b["y"]) * 2 < a["h"] + b["h"])


def in_conn(x, y, w, h):
    for x0, x1, y0, y1 in CONN_BANDS:
        if x - w / 2 < x1 and x + w / 2 > x0 and y - h / 2 < y1 and y + h / 2 > y0:
            return True
    return False


def legal_x_intervals(y, pads, occ, thpads):
    """固定 y 时器件中心的合法 x 区间（TH 膨胀禁区 + 同层占用 + 连接器 + 板框）。"""
    bad = []
    for tx, ty, tw, th in thpads:
        for dx, dy, pw, ph in pads:
            if abs(y + dy - ty) < (ph + th) / 2.0 + SAFE:
                bad.append((tx - (tw + pw) / 2.0 - SAFE - dx,
                            tx + (tw + pw) / 2.0 + SAFE - dx))
    for ox, oy, ow, oh in occ:
        if abs(y - oy) < (oh + BBOX_H_ALL) / 2.0:
            bad.append((ox - (ow + BBOX_W_ALL) / 2.0,
                        ox + (ow + BBOX_W_ALL) / 2.0))
    x0, x1 = EDGE + PAD_W / 2.0, BOARD_W - EDGE - PAD_W / 2.0
    if y - PAD_H / 2.0 < 428 and y + PAD_H / 2.0 > 40:
        bad.append((466 - PAD_W / 2.0, 3471 + PAD_W / 2.0))
    bad = [z for z in bad if z[1] >= x0 and z[0] <= x1]
    bad.sort()
    merged = []
    for lo, hi in bad:
        lo, hi = max(lo, x0), min(hi, x1)
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    allowed = []
    prev = x0
    for lo, hi in merged:
        if lo > prev:
            allowed.append((prev, lo))
        prev = max(prev, hi)
    if x1 > prev:
        allowed.append((prev, x1))
    return allowed


def main():
    global PAD_W, PAD_H, BBOX_W_ALL, BBOX_H_ALL
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    geom = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))
    roles_all = json.load(open(os.path.join(AUTH, "ledroles.json"), encoding="utf-8"))
    tmpl = load_pad_templates()
    bd = build["boards"][0]
    roles = roles_all["1"]
    led_order = [x["ref"] for x in bd["front"] if x["kind"] == "LED"]
    front_by = {x["ref"]: x for x in bd["front"]}
    back_by = {x["ref"]: x for x in bd["back"]}

    parts = []
    led_y = {}
    for k, ref in enumerate(led_order, 1):
        y = LED_Y0 + (k - 1) * LED_PITCH
        led_y[ref] = y
        parts.append({"ref": ref, "kind": "LED", "fp": front_by[ref]["fp"],
                      "layer": 1, "x": LED_X, "y": y, "w": 290, "h": 120, "rot": 0})

    # 正面 IC 限 x<=IC_RIGHT；GAP 16->8->6
    ic_items = []
    for x in bd["front"]:
        if x["kind"] != "IC":
            continue
        d = pl3.dims(x["fp"], geom)
        ic_items.append({"ref": x["ref"], "kind": "IC", "fp": x["fp"],
                         "w0": d["w0"], "h0": d["h0"],
                         "w9": d["w9"], "h9": d["h9"]})
    sol = None
    for gap in (16, 8, 6):
        r = pl3.pack_best(ic_items, gap, 40, IC_RIGHT, REG_Y0, REG_Y1)
        if r[0] is not None:
            sol = (gap, r)
            break
    if sol is None:
        log("板1 正面 IC 在 IC_RIGHT=%d 下 GAP=6 仍装不下" % IC_RIGHT)
        return 1
    gap, r = sol
    for p in r[0]:
        parts.append({"ref": p["ref"], "kind": "IC", "fp": p["fp"],
                      "layer": 1, "x": 40 + p["x"], "y": REG_Y0 + p["y"],
                      "w": p["w"], "h": p["h"], "rot": p["rot"]})

    # 投影正面 TH 焊盘（含 LED）
    thpads = []
    for p in parts:
        if p["layer"] != 1:
            continue
        for q in pad_rects(p["ref"], p["x"], p["y"], p["rot"], tmpl):
            if q["th"]:
                thpads.append((q["x"], q["y"], q["w"], q["h"]))

    # 背面驱动件：3 列走廊 Q=3300/3440, R=3080；低 y 时左侧走廊
    # ledroles 未列出但 back 带 anchor_led 的件也是驱动件，必须同 y。
    anchored = {x["ref"]: x.get("anchor_led") for x in bd["back"] if x.get("anchor_led") in led_y}
    used_back = set()
    placed_info = []
    for k, ref in enumerate(led_order, 1):
        info = roles.get(ref)
        if not info:
            continue
        y = led_y[ref]
        low = (y - 63 < 428)
        for role in ("q", "rled", "rbase"):
            dref = info.get(role)
            if not dref or dref in used_back:
                continue
            item = back_by.get(dref)
            if item is None:
                continue
            d = pl3.dims(item["fp"], geom)
            if role == "q":
                w, h, rot = d["w9"], d["h9"], 90
                pref = (260 if k % 2 else 120) if low else (3300 if k % 2 else 3440)
            else:
                w, h, rot = d["w0"], d["h0"], 0
                pref = 380 if low else 3080
            PAD_W, PAD_H = w, h
            bbox_w = w; bbox_h = h
            BBOX_W_ALL, BBOX_H_ALL = bbox_w, bbox_h
            pads = [(0.0, 0.0, 0.0, 0.0)]  # placeholder replaced below
            pad3 = []
            old = tmpl[dref]["rot"]
            for pin in tmpl[dref]["pins"]:
                lx, ly = rotate(pin["dx"], pin["dy"], -old)
                nx, ny = rotate(lx, ly, rot)
                swap = (old % 180) != (rot % 180)
                pw, ph = (pin["h"], pin["w"]) if swap else (pin["w"], pin["h"])
                pad3.append((nx, ny, pw, ph))
            occ = []
            for pp in parts:
                if pp["layer"] == 2:
                    occ.append((pp["x"], pp["y"], pp["w"], pp["h"]))
            intervals = legal_x_intervals(y, pad3, occ, thpads)
            chosen = None
            if intervals:
                best = None
                for lo, hi in intervals:
                    center = min(max(pref, lo), hi)
                    sc = abs(center - pref)
                    if best is None or sc < best[0]:
                        best = (sc, center, hi - lo)
                chosen = best[1]
                placed_info.append((ref, role, dref, y, chosen, best[2]))
            else:
                placed_info.append((ref, role, dref, y, None, 0))
                continue
            parts.append({"ref": dref, "kind": item["kind"], "fp": item["fp"],
                          "layer": 2, "x": chosen, "y": y,
                          "w": w, "h": h, "rot": rot})
            used_back.add(dref)

    # 补齐 anchor_led 兜底驱动件（roles 缺条目但构建数据已绑定 LED）
    for dref, anch in anchored.items():
        if dref in used_back:
            continue
        item = back_by[dref]
        y = led_y[anch]
        d = pl3.dims(item["fp"], geom)
        role = "q" if item["kind"] == "Q" else "rled"
        if role == "q":
            w, h, rot = d["w9"], d["h9"], 90
            pref = 3300
        else:
            w, h, rot = d["w0"], d["h0"], 0
            pref = 3080
        if y - h / 2 < 428:
            pref = 380
        old = tmpl[dref]["rot"]
        pad3 = []
        for pin in tmpl[dref]["pins"]:
            lx, ly = rotate(pin["dx"], pin["dy"], -old)
            nx, ny = rotate(lx, ly, rot)
            swap = (old % 180) != (rot % 180)
            pw, ph = (pin["h"], pin["w"]) if swap else (pin["w"], pin["h"])
            pad3.append((nx, ny, pw, ph))
        PAD_W, PAD_H = w, h
        BBOX_W_ALL, BBOX_H_ALL = w, h
        occ = [(pp["x"], pp["y"], pp["w"], pp["h"])
               for pp in parts if pp["layer"] == 2]
        intervals = legal_x_intervals(y, pad3, occ, thpads)
        if intervals:
            lo, hi = intervals[0]
            x = min(max(pref, lo), hi)
            parts.append({"ref": dref, "kind": item["kind"], "fp": item["fp"],
                          "layer": 2, "x": x, "y": y, "w": w, "h": h, "rot": rot})
            used_back.add(dref)
            placed_info.append((anch, role, dref, y, x, hi - lo))
        else:
            placed_info.append((anch, role, dref, y, None, 0))

    # 孤立件：按 y 从高到低，在走廊内找合法落点
    iso_defs = [x for x in bd["back"] if x["ref"] not in used_back]
    iso_count = 0
    for item in iso_defs:
        dref = item["ref"]
        d = pl3.dims(item["fp"], geom)
        if item["kind"] == "Q":
            w, h, rot = d["w9"], d["h9"], 90
        else:
            w, h, rot = d["w0"], d["h0"], 0
        old = tmpl[dref]["rot"]
        pad3 = []
        for pin in tmpl[dref]["pins"]:
            lx, ly = rotate(pin["dx"], pin["dy"], -old)
            nx, ny = rotate(lx, ly, rot)
            swap = (old % 180) != (rot % 180)
            pw, ph = (pin["h"], pin["w"]) if swap else (pin["w"], pin["h"])
            pad3.append((nx, ny, pw, ph))
        PAD_W, PAD_H = w, h
        BBOX_W_ALL, BBOX_H_ALL = w, h
        for y in range(2722, 1024, -20):
            occ = [(pp["x"], pp["y"], pp["w"], pp["h"])
                   for pp in parts if pp["layer"] == 2]
            intervals = legal_x_intervals(y, pad3, occ, thpads)
            good = [(lo, hi) for lo, hi in intervals if lo >= 3040]
            if good:
                lo, hi = good[0]
                x = min(max(3300, lo), hi)
                parts.append({"ref": dref, "kind": item["kind"], "fp": item["fp"],
                              "layer": 2, "x": x, "y": float(y),
                              "w": w, "h": h, "rot": rot})
                used_back.add(dref)
                iso_count += 1
                break

    # ---- 报告 ----
    errs = []
    same_ov = 0
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            if parts[i]["layer"] == parts[j]["layer"] and bbox_overlap(parts[i], parts[j]):
                same_ov += 1
                errs.append("同层重叠 %s/%s L%d" % (
                    parts[i]["ref"], parts[j]["ref"], parts[i]["layer"]))
    for p in parts:
        if in_conn(p["x"], p["y"], p["w"], p["h"]):
            errs.append("压连接器 %s" % p["ref"])
        if (p["x"] - p["w"] / 2 < EDGE or p["x"] + p["w"] / 2 > BOARD_W - EDGE
                or p["y"] - p["h"] / 2 < EDGE or p["y"] + p["h"] / 2 > BOARD_H - EDGE):
            errs.append("出界 %s" % p["ref"])

    layers = {}
    th_list, smd_list = [], []
    for p in parts:
        for q in pad_rects(p["ref"], p["x"], p["y"], p["rot"], tmpl):
            (th_list if q["th"] else smd_list).append(q)
    cross_min = None
    for a in th_list:
        for b in smd_list:
            if a["ref"] == b["ref"]:
                continue
            pa = next(z for z in parts if z["ref"] == a["ref"])
            pb = next(z for z in parts if z["ref"] == b["ref"])
            if pa["layer"] == pb["layer"]:
                continue
            d = pad_dist(a, b)
            if cross_min is None or d < cross_min[0]:
                cross_min = (d, a["ref"], a["num"], b["ref"], b["num"])
            if d < SAFE:
                errs.append("跨层 TH-SMD %.2f<6: %s.%s/%s.%s" % (
                    d, a["ref"], a["num"], b["ref"], b["num"]))
    th_th_min = None
    for i, a in enumerate(th_list):
        for b in th_list[i + 1:]:
            if a["ref"] == b["ref"]:
                continue
            pa = next(z for z in parts if z["ref"] == a["ref"])
            pb = next(z for z in parts if z["ref"] == b["ref"])
            if pa["layer"] == pb["layer"]:
                continue
            d = pad_dist(a, b)
            if th_th_min is None or d < th_th_min[0]:
                th_th_min = (d, a["ref"], b["ref"])
            if d < SAFE:
                errs.append("跨层 TH-TH %.2f<6: %s/%s" % (d, a["ref"], b["ref"]))

    ydiffs = []
    for ref in led_order:
        info = roles.get(ref)
        if not info:
            continue
        for role in ("q", "rled", "rbase"):
            dref = info.get(role)
            p = next((z for z in parts if z["ref"] == dref), None)
            if p:
                dy = p["y"] - led_y[ref]
                ydiffs.append((ref, role, dy))
                if abs(dy) > 1e-9:
                    errs.append("y不等 %s %s dy=%.3f" % (ref, role, dy))

    ics = [p for p in parts if p["kind"] == "IC"]
    ic_h = r[1]
    ic_right = max((p["x"] + p["w"] / 2 for p in ics), default=0)
    th_ic_right = max((q["x"] + q["w"] / 2 for q in th_list
                       if q["ref"] in {p["ref"] for p in ics}), default=0)
    back_left = min((q["x"] - q["w"] / 2 for q in smd_list
                     if q["ref"] in {p["ref"] for p in parts
                                     if p["layer"] == 2 and p["x"] >= 3000}), default=0)

    log("IC 装箱实际高度: %d mil / 2338，IC %d 件，GAP=%d，IC bbox 右界=%.1f"
        % (ic_h, len(ics), gap, ic_right))
    log("正面 DIP 最右 TH 焊盘右缘: %.2f" % th_ic_right)
    log("背面窄带最左 SMD 焊盘左缘: %.2f  间隙: %.2f mil"
        % (back_left, back_left - th_ic_right))
    log("同层重叠数: %d" % same_ov)
    log("异层 TH-SMD 最小间距: %.2f mil (%s.%s / %s.%s)" % cross_min)
    log("异层 TH-TH 最小间距: %s" % (
        "%.2f mil (%s / %s)" % th_th_min if th_th_min else "无跨层 TH-TH 对"))
    log("LED-q/rled/rbase y 差非零数: %d / %d" % (
        sum(1 for _, _, dy in ydiffs if abs(dy) > 1e-9), len(ydiffs)))
    log("原 3 失败件新位置与合法区间宽度:")
    for led, role, dref, y, x, w in placed_info:
        if (led, role) in (("LED12", "rled"), ("LED12", "rbase"), ("LED13", "q")):
            log("  %s/%s %s y=%.0f x=%s 合法区间宽=%.1f mil"
                % (led, role, dref, y, ("%.1f" % x) if x is not None else "FAIL", w))
    log("驱动件成功 %d/%d，孤立件成功 %d/%d" % (
        sum(1 for z in placed_info if z[4] is not None), len(placed_info),
        iso_count, len(iso_defs)))
    if errs:
        log("FAIL %d 条" % len(errs))
        for e in errs[:30]:
            log("  " + e)
        return 1
    log("PASS —— DRC 预期 0 Clearance Error（6.0mil 阈值）")
    json.dump({"board": 1, "parts": parts, "avail": [AVAIL_W, AVAIL_H],
               "algo": "rows_bfd_xlayer_v5", "conns": CONNS},
              open(os.path.join(AUTH, "pcb_b1.json"), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
