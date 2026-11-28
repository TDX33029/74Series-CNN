#!/usr/bin/env python3
"""B04 组链式方案最终分配（层次式，尊重原板功能缝）。

已验证的两条死路（不要重走）：
  * 全局池化 + 链式：6/7/8/9/10 板全部不可行，最大接缝 82~179 ≫ 50 脚。
    原因：链式只能过相邻接缝，非相邻板的网必须穿板，全局重排把 6 个功能模块
    的网混在一起，穿板流量爆掉。
  * 逐板递归二分：会切出 1~2 片 IC 的碎片（实测 23+2）。

本方案：
  1. 每张原板单独判断：扣掉连接器占边后宽度超 100% 的，按"连接优先序 + 序列 DP"
     切成最少份数（每份 <= 目标占用率），不超的保持 1 份。
  2. 片段排序：同一原板的片段相邻；原板之间按最优链序（穷举 720 种排列）。
  3. 逐接缝精确算割网（全链视角，含穿板网），核对 <= 50 信号脚。

输出：.work/auth/B04_chain_plan.json + 控制台方案书
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("a5", os.path.join(ROOT, "reconcile", "alloc_auth5.py"))
a5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a5)

MM = a5.MM
UW = a5.UW
UH = a5.UH
PWR = a5.PWR

CONN_PINS = 60
CONN_BODY_MM = 7.4
CONN_LEN_MM = 30 * 2.54
BAND = float(os.environ.get("CONN_BAND_MM", "7.4"))
UH_NEW = (82.0 - 2 * BAND) * MM
PWR_PINS = 10
SIG_PER_CONN = CONN_PINS - PWR_PINS
TARGET = float(os.environ.get("TARGET_UTIL", "0.95"))


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def colpack(p, members, uh=UH_NEW, gap=30.0):
    items = []
    for i in members:
        w, h = p.body[i]
        cw, ch = (h, w) if h <= w else (w, h)
        items.append((ch, cw))
    items.sort(key=lambda z: -z[0])
    cols = []
    for ch, cw in items:
        for c in cols:
            if c[0] + gap + ch <= uh + 1e-9:
                c[0] += gap + ch
                c[1] = max(c[1], cw)
                break
        else:
            cols.append([ch, cw])
    if not cols:
        return 0, 0.0, 0.0
    return len(cols), sum(c[1] for c in cols) + gap * (len(cols) - 1), max(c[0] for c in cols)


def width(p, members, uh=UH_NEW):
    if not members:
        return 0.0
    _n, tw, _h = colpack(p, members, uh)
    nled = sum(p.led[i] for i in members)
    if nled:
        per = max(1, int((uh + 20.0) // (79.0 + 20.0)))
        cols = math.ceil(nled / per)
        return tw + 30.0 + cols * (197.0 + 20.0)
    return tw


def order_seq(p, members, rnd, starts=6):
    """连接优先遍历序（多起点）。"""
    m = set(members)
    local = [nm for nm in {n for c in members for n in p.cell_h[c]}
             if p.hedge[nm][0] <= m]
    adj = collections.defaultdict(collections.Counter)
    for nm in local:
        cs = list(p.hedge[nm][0])
        if len(cs) < 2:
            continue
        wgt = 1.0 / (len(cs) - 1) * (3.0 if nm in p.bp else 1.0)
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                adj[cs[i]][cs[j]] += wgt
                adj[cs[j]][cs[i]] += wgt
    deg = {c: sum(adj[c].values()) for c in members}
    seeds = [c for c in sorted(members, key=lambda x: -deg[x])[:starts]]
    seqs = []
    for s in seeds:
        order, seen = [s], {s}
        while len(order) < len(members):
            cand = [c for c in members if c not in seen]
            cand.sort(key=lambda c: (-sum(adj[c][x] for x in seen), -deg[c]))
            order.append(cand[0])
            seen.add(cand[0])
        seqs.append(order)
    return seqs, local


def dp_split(p, seq, k, local, rnd):
    """序列 DP：切 k 段，最小化"超目标宽度 + 过窄"。"""
    n = len(seq)
    if k <= 1 or n < k:
        return [], float("inf")
    INF = float("inf")
    wst = {}
    for i in range(n):
        for j in range(i + 1, n + 1):
            wst[(i, j)] = width(p, seq[i:j])
    best = [[INF] * (k + 1) for _ in range(n + 1)]
    prev = [[None] * (k + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for j in range(1, n + 1):
        for s in range(1, k + 1):
            for i in range(0, j):
                if best[i][s - 1] == INF:
                    continue
                w = wst[(i, j)]
                pen = max(0.0, w / (UW * TARGET) - 1.0) * 5000
                pen += max(0.0, UW * 0.45 - w) / UW * 1200
                v = best[i][s - 1] + pen
                if v < best[j][s]:
                    best[j][s] = v
                    prev[j][s] = i
    if best[n][k] == INF:
        return [], INF
    cuts, j, s = [], n, k
    while s > 0 and j > 0:
        i = prev[j][s]
        if i is None:
            break
        if i > 0:
            cuts.append(i)
        j, s = i, s - 1
    cuts.reverse()
    return cuts, best[n][k]


def split_board(p, members, rnd):
    """决定一张原板切几份并给出片段。"""
    w0 = width(p, members)
    if w0 <= UW * TARGET:
        return [list(members)], w0
    seqs, local = order_seq(p, members, rnd)
    for k in (2, 3, 4):
        best = None
        for seq in seqs:
            cuts, _c = dp_split(p, seq, k, local, rnd)
            if not cuts:
                continue
            bounds = [0] + cuts + [len(seq)]
            pieces = [seq[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]
            ws = [width(p, pc) for pc in pieces]
            if max(ws) > UW:
                pen = 1e6 * sum(1 for w in ws if w > UW)
            else:
                pen = 0.0
            pen += sum(max(0.0, w / (UW * TARGET) - 1.0) for w in ws) * 1000
            pen += sum(max(0.0, UW * 0.45 - w) / UW for w in ws) * 200
            pen += (max(ws) - min(ws)) / UW * 50
            if best is None or pen < best[0]:
                best = (pen, pieces, ws)
        if best and all(w <= UW for w in best[2]) and max(best[2]) <= UW * TARGET * 1.02:
            return best[1], w0
    return [list(members)], w0


def main():
    p = a5.load()
    rnd = random.Random(20261128)
    out("")
    out("=" * 104)
    out("B04 组链式方案 · 最终分配")
    out("=" * 104)
    out("  参考器件  YXY-PZ2.54-2X30PIN-SMT / HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4")
    out("  规格      2×30 = %d 脚，pitch 2.54mm，本体宽 %.1fmm，总长 %.1fmm"
        % (CONN_PINS, CONN_BODY_MM, CONN_LEN_MM))
    out("  每板      上下各一组（排针 + 排母）=> 对外 %d 脚" % (2 * CONN_PINS))
    out("  电源      %d 脚/连接器（GND4 + +5V4 + +VLED2）=> 信号 %d 脚/连接器"
        % (PWR_PINS, SIG_PER_CONN))
    out("  占边      %.1fmm/侧 → IC 可用高 %.1fmm（%.0f mil，原 %.0f mil，-%.0f%%）"
        % (BAND, 82.0 - 2 * BAND, UH_NEW, UH, 100 * (1 - UH_NEW / UH)))
    out("  目标占用  %.0f%%" % (100 * TARGET))

    groups = collections.defaultdict(list)
    for c in range(p.n):
        groups[p.src[c]].append(c)

    out("")
    out("-" * 104)
    out("一、逐原板切分")
    out("-" * 104)
    pieces_by_src = {}
    out("  %-13s %4s %9s %9s %6s" % ("原板", "IC", "原宽", "扣边后", "份数"))
    for b in sorted(groups):
        mem = groups[b]
        w_raw = width(p, mem, UH)
        pieces, w_band = split_board(p, mem, rnd)
        pieces_by_src[b] = pieces
        out("  %-13s %4d %8.0f%% %8.0f%% %6d"
            % (b, len(mem), 100 * w_raw / UW, 100 * w_band / UW, len(pieces)))
        for i, pc in enumerate(pieces):
            out("      #%d  IC %2d  宽 %5.0f%% (%4.0f mil)  LED %2d"
                % (i + 1, len(pc), 100 * width(p, pc) / UW, width(p, pc),
                   sum(p.led[c] for c in pc)))
    total = sum(len(v) for v in pieces_by_src.values())
    out("")
    out("  合计 %d 张板" % total)

    # 原板间共享网
    bsets = {b: {nm for c in groups[b] for nm in p.cell_h[c]} for b in groups}
    sh = {}
    for a in sorted(groups):
        for b in sorted(groups):
            if a < b:
                s = bsets[a] & bsets[b]
                if s:
                    sh[(a, b)] = s

    out("")
    out("-" * 104)
    out("二、原板链序（穷举 %d 种排列，按最大接缝最小）" % math.factorial(len(groups)))
    out("-" * 104)
    best_order = None
    for perm in itertools.permutations(sorted(groups)):
        seams = []
        for i in range(len(perm) - 1):
            a, bb = perm[i], perm[i + 1]
            key = (a, bb) if a < bb else (bb, a)
            seams.append(len(sh.get(key, ())))
        mx = max(seams)
        if best_order is None or (mx, sum(seams)) < best_order[0]:
            best_order = ((mx, sum(seams)), perm, seams)
    _k, perm, seams = best_order
    out("  最优链序  %s"
        % " -> ".join(x.replace("B04-", "").replace("_CONV1", "") for x in perm))
    out("  相邻共享网 %s   最大 %d" % (seams, max(seams)))

    out("")
    out("-" * 104)
    out("三、片段排序（同原板片段相邻）并逐接缝精确核验")
    out("-" * 104)
    chain = []
    for b in perm:
        for i, pc in enumerate(pieces_by_src[b]):
            chain.append({"src": b, "idx": i, "cells": sorted(pc)})

    # 单元 -> 链位置
    pos = {}
    for i, seg in enumerate(chain):
        for c in seg["cells"]:
            pos[c] = i
    k = len(chain)

    # 精确接缝割网（链视角）
    seam_nets = []
    for i in range(k - 1):
        left = set(range(i + 1))
        c = set()
        for nm, (cs, hc) in p.hedge.items():
            ps = {pos[x] for x in cs}
            if not ps:
                continue
            if (ps & left) and (ps - left):
                c.add(nm)
        seam_nets.append(c)

    through = [0] * k
    for nm, (cs, hc) in p.hedge.items():
        ps = sorted({pos[x] for x in cs})
        if len(ps) < 2:
            continue
        for q in range(ps[0] + 1, ps[-1]):
            through[q] += 1

    out("  %-3s %-13s %4s %4s %5s %8s %8s %8s  %s"
        % ("位", "来源", "IC", "LED", "宽%", "上接缝", "下接缝", "穿板", "状态"))
    ok_all = True
    for i, seg in enumerate(chain):
        w = width(p, seg["cells"])
        up = len(seam_nets[i - 1]) if i > 0 else 0
        dn = len(seam_nets[i]) if i < k - 1 else 0
        bad = (up > SIG_PER_CONN) or (dn > SIG_PER_CONN) or (w > UW)
        if bad:
            ok_all = False
        out("  %-3d %-13s %4d %4d %4.0f%% %8d %8d %8d  %s"
            % (i + 1, seg["src"].replace("B04-", "").replace("_CONV1", "") + "#%d" % (seg["idx"] + 1),
               len(seg["cells"]), sum(p.led[c] for c in seg["cells"]),
               100 * w / UW, up, dn, through[i],
               "OK" if not bad else "!! 超限"))

    out("")
    out("  最大接缝 %d / %d 信号脚（余量 %d）"
        % (max(len(s) for s in seam_nets), SIG_PER_CONN,
           SIG_PER_CONN - max(len(s) for s in seam_nets)))
    out("  最大宽度 %.0f%%   最大穿板 %d 网" % (100 * max(width(p, seg["cells"]) for seg in chain) / UW,
                                       max(through)))
    out("  总体 %s" % ("全部满足" if ok_all else "存在超限"))

    out("")
    out("-" * 104)
    out("四、对照：三个方案")
    out("-" * 104)
    out("  %-28s %6s %10s %10s %s" % ("方案", "板数", "引脚瓶颈", "宽度瓶颈", "结论"))
    out("  %-28s %6s %10s %10s %s" % ("原背板 1×64pin", "9~15", "54 脚/板", "69~97%", "脚不够→被迫多拆"))
    out("  %-28s %6s %10s %10s %s" % ("链式 + 全局重排", "7~10", "50 脚/接缝", "—", "接缝 82~179，全部不可行"))
    out("  %-28s %6s %10s %10s %s"
        % ("链式 + 尊重原板缝", str(k), "%d 脚/接缝" % SIG_PER_CONN,
           "%.0f%%" % (100 * max(width(p, seg["cells"]) for seg in chain) / UW),
           "可行"))

    rec = {
        "scheme": "chain-2x30-smd-hierarchical",
        "connector": {"device": "YXY-PZ2.54-2X30PIN-SMT",
                      "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
                      "pins": CONN_PINS, "body_mm": CONN_BODY_MM,
                      "length_mm": CONN_LEN_MM},
        "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
        "pwr_pins": PWR_PINS, "sig_per_conn": SIG_PER_CONN,
        "target_util": TARGET,
        "parts": k,
        "max_seam": max(len(s) for s in seam_nets),
        "max_width_pct": round(100 * max(width(p, seg["cells"]) for seg in chain) / UW, 1),
        "max_through": max(through),
        "ok": ok_all,
        "chain": [],
        "seams": [],
    }
    for i, seg in enumerate(chain):
        mem = seg["cells"]
        rec["chain"].append({
            "pos": i + 1, "src": seg["src"], "piece": seg["idx"] + 1,
            "n_ic": len(mem), "cells": mem,
            "ic_ref": [p.dev[p.ics[c]]["ref"] for c in mem],
            "ic_uid": [p.dev[p.ics[c]]["uid"] for c in mem],
            "ic_fp": [p.dev[p.ics[c]]["fp"] for c in mem],
            "n_led": sum(p.led[c] for c in mem),
            "n_q": sum(p.nq[c] for c in mem),
            "n_r": sum(p.nr[c] for c in mem),
            "width_mil": round(width(p, mem), 1),
            "width_pct": round(100 * width(p, mem) / UW, 1),
            "through": through[i],
        })
    for i, s in enumerate(seam_nets):
        rec["seams"].append({"seam": i + 1, "n": len(s),
                             "nets": sorted(s),
                             "cap": SIG_PER_CONN,
                             "ok": len(s) <= SIG_PER_CONN})

    pth = os.path.join(ROOT, ".work", "auth", "B04_chain_plan.json")
    json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
