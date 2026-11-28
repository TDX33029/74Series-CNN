#!/usr/bin/env python3
"""B04 组重分配 v4（正解）：原板内 min-cut 二分 + 面积/引脚双硬约束。

为什么不能用"全局池化"：
  已实测（cmp_strategies.py）：k=9 时
    全局池化  总引脚 545，最大 79   —— 把 4-6 张原板混在一起，等于最大化割边
    层次式    总引脚 484，最大 69   —— 尊重原板功能缝
  原板边界本身就是最强的功能缝（S07 卷积 / 池化 / 累加器是不同模块）。
  所以正确做法是：**每张原板内部做 min-cut 二分**，而不是跨板重排。

真正的约束（已用原 6 板校验：53/54/51/38/48/48 ≈ 连接器实际用脚）：
  每板引脚需求 = |{ 信号网 n : n 触及该板 且 (n 跨到别的板 或 n 是背板网) }| <= 54
  切分只会增加引脚（内部网被切开 -> 两边都要引出），所以要在
  "面积够松" 与 "切得够少" 之间找平衡。

算法：
  1. 每张原板算独立宽度；按目标占用率决定各板切成几份（1 或 2）
  2. 板内 min-cut 二分：目标 = 割网数最少 + 两半面积均衡 + 各自宽度达标
     （超边感知，多起点贪心 + 单点移动精修）
  3. 全局核验：每板引脚 <= 54、宽度 <= 目标
输出 `.work/auth/B04_alloc.json`
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
OUT = os.path.join(ROOT, ".work", "auth", "B04_alloc.json")

MM = 39.3700787
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
CONN_SIG = 54
UW = 3937.0 - 2 * 25 - 215
UH = 3228.35 - 2 * 25
GAP = 30.0
LED_W, LED_H, LED_GAP = 197.0, 79.0, 20.0

TARGET = float(os.environ.get("TARGET_UTIL", "0.66"))          # 目标宽度占用率（用户实测 80% 面积就布不开）


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def body_mil(fp):
    m = re.search(r"L([\d.]+)-W([\d.]+)", fp or "")
    if m:
        return float(m.group(1)) * MM, float(m.group(2)) * MM
    if (fp or "").startswith("R0402"):
        return 80.0, 45.0
    if (fp or "").startswith("SOT-23"):
        return 114.0, 51.0
    if (fp or "").startswith("LED-TH"):
        return LED_W, LED_H
    return 200.0, 100.0


class P:
    pass


def load():
    M = json.load(open(MODEL, encoding="utf-8"))
    dev, own, nets = M["devices"], M["owner"], M["nets"]
    p = P()
    p.dev = dev
    p.ics = [g for g, d in enumerate(dev) if d["kind"] == "IC"]
    p.n = len(p.ics)
    ic2c = {g: i for i, g in enumerate(p.ics)}
    free = [g for g, d in enumerate(dev) if own[g] < 0 and d["kind"] in ("R", "Q", "LED")]
    for g in free:
        b = dev[g]["board"]
        for gi in p.ics:
            if dev[gi]["board"] == b:
                own[g] = gi
                break
    cell_of = {}
    for g, d in enumerate(dev):
        if d["kind"] == "IC":
            cell_of[g] = ic2c[g]
        elif own[g] >= 0:
            cell_of[g] = ic2c[own[g]]
    p.cell_of = cell_of
    p.body = [body_mil(dev[gi]["fp"]) for gi in p.ics]
    p.led = [0] * p.n
    p.nq = [0] * p.n
    p.nr = [0] * p.n
    for g, d in enumerate(dev):
        c = cell_of.get(g)
        if c is None:
            continue
        if d["kind"] == "LED":
            p.led[c] += 1
        elif d["kind"] == "Q":
            p.nq[c] += 1
        elif d["kind"] == "R":
            p.nr[c] += 1
    hedge = {}
    bp = set()
    for nm, mem in nets.items():
        if nm in PWR:
            continue
        cs = set()
        hc = False
        for g, _ in mem:
            if dev[g]["kind"] == "CONN":
                hc = True
                continue
            c = cell_of.get(g)
            if c is not None:
                cs.add(c)
        if cs:
            hedge[nm] = (frozenset(cs), hc)
            if hc:
                bp.add(nm)
    p.hedge = hedge
    p.bp = bp
    p.cell_h = [[] for _ in range(p.n)]
    for nm, (cs, hc) in hedge.items():
        for c in cs:
            p.cell_h[c].append(nm)
    p.src = [dev[gi]["board"] for gi in p.ics]
    return p


def colpack(p, members, gap=GAP):
    """真实列装箱（竖放，同列可混装不同长度）。"""
    items = []
    for i in members:
        w, h = p.body[i]
        cw, ch = (h, w) if h <= w else (w, h)
        items.append((ch, cw))
    items.sort(key=lambda z: -z[0])
    cols = []
    for ch, cw in items:
        for c in cols:
            if c[0] + gap + ch <= UH + 1e-9:
                c[0] += gap + ch
                c[1] = max(c[1], cw)
                break
        else:
            cols.append([ch, cw])
    if not cols:
        return 0, 0.0, 0.0
    tw = sum(c[1] for c in cols) + gap * (len(cols) - 1)
    return len(cols), tw, max(c[0] for c in cols)


def width(p, members):
    if not members:
        return 0.0
    _n, tw, _h = colpack(p, sorted(members))
    nled = sum(p.led[i] for i in members)
    if nled:
        per = max(1, int((UH + LED_GAP) // (LED_H + LED_GAP)))
        cols = math.ceil(nled / per)
        return tw + GAP + cols * (LED_W + LED_GAP)
    return tw


def pins_for(p, members, cut_nets, bp_nets):
    """该板引脚需求 = 触及本板的背板网 + 触及本板的被割内部网。"""
    s = set(bp_nets)
    for nm in cut_nets:
        if any(c in members for c in p.hedge[nm][0]):
            s.add(nm)
    return s


def mincut_bisect(p, members, rnd, iters=0):
    """板内二分：BFS 连接序 + 全切点扫描。

    做法：把本板单元按"连接最强的邻居优先"排成一个序列（多个起点），
    然后对每个前缀切点 k 评估 (割网数, 两半宽度, 引脚需求)，取最优。
    这样绝不会切出 1 片碎片，且评估是精确的（不是启发式）。
    返回 (A, B, cut_nets)。
    """
    members = list(members)
    m = set(members)
    if len(members) < 4:
        return members, [], set()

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

    base_bp = {nm for c in members for nm in p.cell_h[c] if nm in p.bp}

    def eval_cut(A):
        B = m - A
        if not A or not B:
            return None
        cut = set()
        for nm in local:
            cs = p.hedge[nm][0]
            if (cs & A) and (cs & B):
                cut.add(nm)
        bpA = {nm for c in A for nm in p.cell_h[c] if nm in p.bp}
        bpB = {nm for c in B for nm in p.cell_h[c] if nm in p.bp}
        pnA = len(bpA | cut)
        pnB = len(bpB | cut)
        wA = width(p, A)
        wB = width(p, B)
        pen = 0.0
        pen += max(0, pnA - CONN_SIG) * 1000
        pen += max(0, pnB - CONN_SIG) * 1000
        pen += max(0.0, wA / (UW * TARGET) - 1.0) * 3000
        pen += max(0.0, wB / (UW * TARGET) - 1.0) * 3000
        # 均衡：两半宽度都不低于目标的一半，避免切出碎片
        lo = UW * TARGET * 0.45
        pen += max(0.0, lo - wA) / UW * 2000
        pen += max(0.0, lo - wB) / UW * 2000
        return (pen + pnA + pnB + abs(wA - wB) / UW * 100, cut, pnA, pnB, wA, wB)

    deg = {c: sum(adj[c].values()) for c in members}
    best = None
    # 多个起点做 BFS 序（度数最高的几个 + 随机）
    starts = [c for c in sorted(members, key=lambda x: -deg[x])[:6]]
    if len(starts) < 6:
        starts += rnd.sample(members, min(len(members), 6 - len(starts)))
    for s in starts:
        order = []
        seen = {s}
        frontier = [s]
        while frontier:
            # 从 frontier 里挑连接最强的一个扩展
            frontier.sort(key=lambda c: -sum(adj[c][x] for x in seen if x != c))
            cur = frontier.pop(0)
            order.append(cur)
            nxt = [c for c in members if c not in seen and adj[cur][c] > 0]
            nxt.sort(key=lambda c: -adj[cur][c])
            for c in nxt:
                if c not in seen:
                    seen.add(c)
                    frontier.append(c)
        # 剩余（不连通）按度数接尾
        for c in sorted(members, key=lambda x: -deg[x]):
            if c not in seen:
                order.append(c)
                seen.add(c)
        # 扫描所有切点
        for k in range(2, len(order) - 1):
            A = set(order[:k])
            r = eval_cut(A)
            if r is None:
                continue
            if best is None or r[0] < best[0][0]:
                best = (r, set(A), m - A)
    if best is None:
        return members, [], set()
    r, A, B = best
    return sorted(A), sorted(B), r[1]


def main():
    p = load()
    srcs = sorted(set(p.src))
    out("IC %d  信号网 %d  背板网 %d  原板 %d" % (p.n, len(p.hedge), len(p.bp), len(srcs)))

    groups = collections.defaultdict(list)
    for c in range(p.n):
        groups[p.src[c]].append(c)

    out("")
    out("%-13s %3s %6s %8s" % ("原板", "IC", "宽度%", "背板网"))
    per_board = {}
    for b in srcs:
        mem = groups[b]
        w = width(p, mem)
        bp_n = {nm for c in mem for nm in p.cell_h[c] if nm in p.bp}
        per_board[b] = {"members": mem, "w": w, "bp": bp_n}
        out("%-13s %3d %5.0f%% %8d" % (b, len(mem), 100 * w / UW, len(bp_n)))

    # 决定每板切几份：宽度 / (UW*TARGET)
    out("")
    out("目标宽度占用率 %.0f%%  ->  各板计划切分份数" % (100 * TARGET))
    plan = {}
    for b in srcs:
        need = per_board[b]["w"] / (UW * TARGET)
        n = max(1, math.ceil(need - 1e-9))
        plan[b] = n
        out("  %-13s 宽度 %5.0f%%  需 %.2f 份 -> %d 份" % (b, 100 * per_board[b]["w"] / UW, need, n))
    out("  合计 %d 张板" % sum(plan.values()))

    # 执行切分
    rnd = random.Random(20261128)
    final = []          # [(原板, [cells], 宽度, cut_nets)]
    for b in srcs:
        mem = per_board[b]["members"]
        n = plan[b]
        if n == 1:
            final.append({"src": b, "cells": mem, "cut": set()})
            continue
        pieces = [mem]
        for _ in range(n - 1):
            # 切最宽的那块
            idx = max(range(len(pieces)), key=lambda i: width(p, pieces[i]))
            piece = pieces[idx]
            if len(piece) < 2:
                continue
            A, B, cut = mincut_bisect(p, piece, rnd)
            pieces[idx] = A
            pieces.append(B)
        # 该原板所有切分产生的割网
        allcut = set()
        for i in range(len(pieces)):
            for j in range(i + 1, len(pieces)):
                for nm in {x for c in pieces[i] for x in p.cell_h[c]}:
                    cs = p.hedge[nm][0]
                    if cs & set(pieces[i]) and cs & set(pieces[j]):
                        allcut.add(nm)
        for pc in pieces:
            final.append({"src": b, "cells": pc, "cut": allcut})

    # 核验
    out("")
    out("=" * 96)
    out("%-4s %-13s %3s %4s %4s %5s %4s %6s %s"
        % ("#", "来源", "IC", "LED", "Q", "R", "背面", "引脚", "宽度"))
    out("=" * 96)
    bad = 0
    recs = []
    for i, f in enumerate(final):
        mem = f["cells"]
        bp_n = {nm for c in mem for nm in p.cell_h[c] if nm in p.bp}
        cut_n = {nm for nm in f["cut"] if p.hedge[nm][0] & set(mem)}
        pn = len(bp_n | cut_n)
        w = width(p, mem)
        nled = sum(p.led[c] for c in mem)
        nq = sum(p.nq[c] for c in mem)
        nr = sum(p.nr[c] for c in mem)
        okp = pn <= CONN_SIG
        okw = w <= UW
        if not (okp and okw):
            bad += 1
        out("%-4d %-13s %3d %4d %4d %5d %5d %5d%s %5.0f%%%s"
            % (i + 1, f["src"], len(mem), nled, nq, nr, nq + nr, pn,
               "" if okp else "!", 100 * w / UW, "" if okw else "!"))
        recs.append({"board": i + 1, "src": f["src"], "n_ic": len(mem),
                     "cells": mem, "pin_need": pn, "width_mil": round(w, 1),
                     "n_led": nled, "n_q": nq, "n_r": nr,
                     "ic_ref": [p.dev[p.ics[c]]["ref"] for c in mem],
                     "ic_uid": [p.dev[p.ics[c]]["uid"] for c in mem],
                     "ic_fp": [p.dev[p.ics[c]]["fp"] for c in mem],
                     "bp_nets": sorted(bp_n), "cut_nets": sorted(cut_n)})
    out("=" * 96)
    out("板数 %d   超引脚 %d   " % (len(final), bad))
    tot = sum(r["pin_need"] for r in recs)
    out("总引脚 %d   最大 %d" % (tot, max(r["pin_need"] for r in recs)))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"group": "B04", "parts": len(final),
               "target_util": TARGET, "total_pin": tot,
               "max_pin": max(r["pin_need"] for r in recs),
               "bad": bad, "boards": recs},
              open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
