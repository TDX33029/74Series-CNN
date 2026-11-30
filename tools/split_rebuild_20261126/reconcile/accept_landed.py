#!/usr/bin/env python3
"""主控独立验收：一板一验，不复用落地器的任何结论（E5）。

判据（全部自己重跑、自己算）：
  A1  器件集合 == build 的 front+back + J1~J4，无缺/多/重复位号
  A2  每件 bbox 中心 vs pcb_bN.json 目标 <= 2 mil（必须 --include-bbox）
  A3  pcb dump: partial 字段消失（板框已画）+ copperLayers == 6
  A4  连接器成对: hypot(J1-J2)<=1、hypot(J3-J4)<=1、|J1.y+J3.y-3228.346|<=1
  A5  V9: 单列板 LED-驱动件 dx>1000 的比例 <= 5%
  A6  pcb save 返回 saved:true（落地器已做；这里只记录不重复保存）

DRC 由调用方另外跑 eda_drc.py（耗时长，分开做）。

用法:
  python -I reconcile/accept_landed.py --group B05 --board 1
  python -I reconcile/accept_landed.py --group B05 --all
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcb_land2 import cur_window, pcb_comps, bbox_center, cli, parse_json  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
H_MIL = 82.0 * 39.3700787


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def pcb_uuid(gname, bno):
    sp = load(os.path.join(AUTH, "split_projects.json"))
    rec = sp[gname]["boards"]
    for k, v in rec.items():
        if re.search(r"-%d_?" % bno, k):
            return v["p"]
    return list(rec.values())[bno - 1]["p"]


def check(gname, bno, win):
    doc = pcb_uuid(gname, bno)
    build = load(os.path.join(AUTH, "%s_build.json" % gname))
    bd = build["boards"][bno - 1]
    want = [x["ref"] for x in bd["front"] + bd["back"]]
    lay = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)))
    parts = {p["ref"]: p for p in lay["parts"]}
    conns = lay.get("conns") or {}
    ext_refs = [e["ref"] for e in (bd.get("ext_conns") or [])
                if e["ref"] in parts]
    want_all = want + list(conns) + ext_refs

    log("")
    log("=" * 72)
    log("%s 板%d  pcb=%s  期望 %d 器件 + %d 连接器"
        % (gname, bno, doc, len(want), len(conns)))
    errs = []

    # ---- A1 器件集合 ----
    comps = pcb_comps(win, doc)
    byref = {}
    for c in comps:
        r = c.get("designator")
        byref.setdefault(r, []).append(c)
    miss = [r for r in want_all if r not in byref]
    extra = [r for r in byref if r not in want_all]
    dup = [r for r, v in byref.items() if len(v) > 1]
    if miss or extra or dup:
        errs.append("A1 集合不符 缺%d 多%d 重复%d 缺=%s 多=%s 重=%s"
                    % (len(miss), len(extra), len(dup),
                       miss[:5], extra[:5], dup[:5]))
    else:
        log("  A1 器件集合 PASS：%d 件完全一致" % len(comps))

    # ---- A2 bbox 中心 ----
    nobox, drift = [], []
    maxd = 0.0
    for ref in want_all:
        c = byref.get(ref, [None])[0]
        if not c:
            continue
        ctr = bbox_center(c)
        if ctr is None:
            nobox.append(ref)
            continue
        if ref in conns:
            # pcb_bN.json 的 conns 已经是“最终 bbox 中心”（层间镜像修正已烘焙），
            # 这里直接比，不能再套 ±59.762（再套一次会把正确位置判成 59.76 超差）。
            tx, ty = conns[ref][0], conns[ref][1]
        else:
            tx, ty = parts[ref]["x"], parts[ref]["y"]
        d = max(abs(ctr[0] - tx), abs(ctr[1] - ty))
        maxd = max(maxd, d)
        if d > 2.0:
            drift.append((ref, round(d, 2)))
    if nobox:
        errs.append("A2 %d 件拿不到 bbox（不许 skip）: %s" % (len(nobox), nobox[:5]))
    if drift:
        errs.append("A2 坐标超差 %d 件: %s" % (len(drift), drift[:6]))
    elif not nobox:
        log("  A2 坐标 PASS：%d 件全部核到 bbox 中心，最大偏差 %.4f mil"
            % (len(want_all), maxd))

    # ---- A3 板框 + 六层（自己 parse dump 原文）----
    rc, out = cli(["pcb", "dump", "--window", win, "--doc", doc], 300)
    m_cl = re.search(r'"copperLayers"\s*:\s*(\d+)', out)
    has_partial = '"partial"' in out
    ncl = int(m_cl.group(1)) if m_cl else -1
    if has_partial:
        m_p = re.search(r'"partial"\s*:\s*(\[[^\]]*\]|"[^"]*")', out)
        errs.append("A3 板框未画（dump 有 partial 字段）: %s"
                    % (m_p.group(1)[:120] if m_p else "?"))
    if ncl != 6:
        errs.append("A3 copperLayers=%d（应为 6）" % ncl)
    if not has_partial and ncl == 6:
        log("  A3 板框+六层 PASS：partial 字段消失，copperLayers=6")

    # ---- A4 连接器成对（**焊盘级物理重合**，不是 bbox 中心）----
    # 🚨 这里曾经用 bbox 中心判，结果 4 块板全判了假 PASS：
    # 连接器是双排封装，背面镜像后两排位置关系翻转，
    # bbox 中心重合时焊盘仍错开 59.76 mil（实测 0/60）。
    rc, dout = cli(["pcb", "dump", "--window", win, "--doc", doc], 600)
    dmp = parse_json(dout) or {}
    dc = {c.get("designator"): c for c in (dmp.get("components") or [])}

    def pxy(ref):
        return sorted((round(p["x"], 2), round(p["y"], 2))
                      for p in ((dc.get(ref) or {}).get("pads") or []))

    if not all(r in dc for r in conns):
        errs.append("A4 连接器不全 期望 %s 实到 %s"
                    % (sorted(conns), sorted(r for r in dc if r in ("J1", "J2", "J3", "J4"))))
    else:
        for a, b in (("J1", "J2"), ("J3", "J4")):
            if a not in conns or b not in conns:
                continue
            pa, pb = pxy(a), pxy(b)
            if not pa or not pb:
                errs.append("A4 %s/%s 无焊盘数据" % (a, b))
                continue
            la = int((dc.get(a) or {}).get("layer") or 1)
            lb = int((dc.get(b) or {}).get("layer") or 1)
            cy = lambda r: sum(v for _, v in pxy(r)) / len(pxy(r))
            if la == lb:
                # 用户 2026-11-30 最终口径：端板在同一面“上边一个、下边一个”。
                # 中间板才是正反各一、每侧共四个。
                ba, bb = (dc.get(a) or {}).get("bbox") or {}, (dc.get(b) or {}).get("bbox") or {}
                ya = (ba.get("minY", 0) + ba.get("maxY", 0)) / 2.0
                yb = (bb.get("minY", 0) + bb.get("maxY", 0)) / 2.0
                if abs(ya - yb) > 1000:
                    hi, lo = (ba, bb) if ya > yb else (bb, ba)
                    gap = hi.get("minY", 0) - lo.get("maxY", 0)
                    pya = sum(y for _, y in pa) / len(pa)
                    pyb = sum(y for _, y in pb) / len(pb)
                    top_y = 2993.0 if la == 1 else 3052.762
                    bot_y = 175.5845 if la == 1 else 235.3465
                    log("  A4 %s/%s 同面上下各一：上 y=%.2f 下 y=%.2f, 本体间距 %.3f mil, 焊盘 %d/%d, 焊盘中心和 %.3f"
                        % (a, b, max(ya, yb), min(ya, yb), gap, len(pa), len(pb), pya + pyb))
                    if (abs(max(ya, yb) - top_y) > 2.0 or
                            abs(min(ya, yb) - bot_y) > 2.0 or
                            gap < 6.0 or len(pa) != 60 or len(pb) != 60 or
                            abs(pya + pyb - H_MIL) > 0.5):
                        errs.append("A4 %s/%s 同面上下各一不合格 上%.2f(期望%.2f) 下%.2f(期望%.2f) 间距%.3f 焊盘中心和%.2f"
                                    % (a, b, max(ya, yb), top_y, min(ya, yb), bot_y, gap, pya + pyb))
                    continue
                # 兼容旧的“同面两排相邻”判据
                dy = cy(b) - cy(a)
                same = sum(1 for x, y in pa
                           if any(abs(x - u) <= 0.05 and
                                  abs((y + dy) - v) <= 0.05 for u, v in pb))
                gap = (bb.get("minY", 0) - ba.get("maxY", 0))
                log("  A4 %s/%s 同面两排：焊盘对位 %d/%d, 沿 y 错位 %.3f, 本体间距 %.3f mil"
                    % (a, b, same, len(pa), dy, gap))
                if same < len(pa) or gap < 6.0:
                    errs.append("A4 %s/%s 同面两排不合格 对位 %d/%d 间距 %.3f"
                                % (a, b, same, len(pa), gap))
                continue
            same = len(set(pa) & set(pb))
            worst = max(min(math.hypot(x - u, y - v) for u, v in pb)
                        for x, y in pa)
            log("  A4 %s∩%s 焊盘重合 %d/%d, 最大偏差 %.4f mil"
                % (a, b, same, len(pa), worst))
            if same < len(pa) or worst > 0.05:
                errs.append("A4 %s∩%s 焊盘未重合 %d/%d (%.3f mil)"
                            % (a, b, same, len(pa), worst))
        if "J1" in conns and "J3" in conns:
            sj = cy("J1") + cy("J3")
            log("  A4 焊盘质心 y_top+y_bot=%.3f/%.3f" % (sj, H_MIL))
            # 焊盘坐标只有 2 位小数，质心量化误差实测 0.046 mil
            if abs(sj - H_MIL) > 0.5:
                errs.append("A4 焊盘质心镜像不对称 %.3f vs %.3f" % (sj, H_MIL))
        # 端板单面连接器：只保留一侧，必须与外端排针同时存在
        log("  A4 端板单面：保留 %s" % ",".join(sorted(conns)))

    # ---- A5 V9 驱动件贴近度（单列板）----
    rf = os.path.join(AUTH, "%s_ledroles.json" % gname)
    if os.path.exists(rf):
        roles = load(rf)
        ro = roles.get(str(bno)) or roles.get(bno) or {}
        pos = {r: c for r, c in ((p["ref"], p) for p in lay["parts"])}
        ncol = len(set(p.get("col", 0) for p in lay["parts"]
                       if p["ref"].startswith("LED")))
        tot = far = 0
        for led, info in ro.items():
            lp = pos.get(led)
            if not lp:
                continue
            for key in ("q", "rled", "rbase"):
                d = pos.get(info.get(key))
                if not d:
                    continue
                tot += 1
                if abs(d["x"] - lp["x"]) > 1000.0 or abs(d["y"] - lp["y"]) > 1e-6:
                    far += 1
        rate = 100.0 * far / max(tot, 1)
        tag = "（双列板，不判）" if ncol > 1 else ""
        log("  A5 驱动件贴近: %d/%d 远置 = %.1f%% %s"
            % (far, tot, rate, tag))
        if ncol <= 1 and tot and rate > 5.0:
            errs.append("A5 驱动件远置 %.1f%% > 5%%（K36 回归）" % rate)

    if errs:
        log("板%d  FAIL" % bno)
        for e in errs:
            log("   " + e)
        return False
    log("板%d  PASS（A1~A5 全绿）" % bno)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    gname = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not gname:
        log("未知组 %s" % a.group)
        return 2
    win = cur_window()
    if not win:
        log("!! 取不到 windowId")
        return 2
    # 必须先切工程
    from pcb_land2 import open_project
    if not open_project(win, sp[gname]["uuid"], gname):
        return 2

    n = len(load(os.path.join(AUTH, "%s_build.json" % gname))["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]
    ok = 0
    bad = []
    for b in bnos:
        try:
            if check(gname, b, win):
                ok += 1
            else:
                bad.append(b)
        except Exception as e:
            log("板%d  异常 %s" % (b, e))
            bad.append(b)
    log("")
    log("=" * 72)
    log("%s: %d/%d 板 PASS" % (gname, ok, len(list(bnos))))
    if bad:
        log("  FAIL 板: %s" % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
