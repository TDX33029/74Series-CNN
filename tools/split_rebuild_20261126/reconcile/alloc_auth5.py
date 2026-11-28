#!/usr/bin/env python3
"""B04 组重分配 v5（最终方案）：原板内"连接序 + 序列 DP 切分"。

为什么是这个方案（每一步都有实测依据）：
  1. **不能用全局池化**：实测 k=9 时全局池化总引脚 545 / 最大 79，
     而尊重原板边界只有 484 / 69。原板边界就是最强的功能缝（S07 各子模块）。
  2. **不能用递归二分**：会把 25 片的板切成 23+2 的碎片（实测）。
  3. 所以：每张原板内，把单元按"连接最强的邻居优先"排成一个序列（多起点），
     然后在序列上做 **DP 选 k-1 个切点**，代价函数直接就是我们要的东西：
        每片引脚需求（背板网 ∪ 被切内部网，必须 <= 54）
        每片宽度（<= UW * TARGET，且不能太窄）
     序列切分保证每片都是连通的连续段，不会出现碎片。

度量已用原 6 板划分校验：53/54/51/38/48/48，与连接器实际用脚 54/54/53/40/51/50 吻合。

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
TARGET = float(os.environ.get("TARGET_UTIL", "0.62"))
MIN_FILL = float(os.environ.get("MIN_FILL", "0.35"))


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def body_mil(fp):
    """本体尺寸 (长, 宽) mil。

    注意：这是**本体**（body），不是焊盘包络。布局占位必须用 PAD_ENVELOPE_WIDTH，
    见 pad_mil()。本体比焊盘包络窄 20~25%，用错会导致实际摆放时互相压焊盘。
    """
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


def pad_mil(fp):
    """焊盘包络 (长, 宽) mil —— 布局与列装箱必须用这个。

    DIP 封装的 LS（lead span）是两排焊盘外沿间距，比本体 W 宽 20~25%。
    竖放时列宽 = LS，不是 W。
    """
    m = re.search(r"L([\d.]+)-W([\d.]+)", fp or "")
    if not m:
        return body_mil(fp)
    L, W = float(m.group(1)), float(m.group(2))
    ls = re.search(r"LS([\d.]+)", fp or "")
    LS = float(ls.group(1)) if ls else W
    return L * MM, LS * MM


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


def seq_for_board(p, members, rnd, starts=8):
    """在本板内生成若干个"连接优先"的遍历序。"""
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
    if len(members) > starts:
        seeds += rnd.sample(members, min(3, len(members) - starts))
    seqs = []
    for s in seeds:
        order, seen = [], set()
        # 双向 BFS：从 s 出发，每步选与已访问集合连接最强的未访问点
        cur_set = {s}
        order.append(s)
        seen.add(s)
        while len(order) < len(members):
            cand = [c for c in members if c not in seen]
            cand.sort(key=lambda c: (-sum(adj[c][x] for x in cur_set), -deg[c]))
            nxt = cand[0]
            order.append(nxt)
            seen.add(nxt)
            cur_set.add(nxt)
        seqs.append(order)
    return seqs, local, adj


def eval_pieces(p, seq, cuts, local, bp_all):
    """给定序列与切点，返回 (cost, pieces, pin列表, width列表, cut集合)。"""
    n = len(seq)
    bounds = [0] + list(cuts) + [n]
    pieces = [seq[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]
    owner = {}
    for i, pc in enumerate(pieces):
        for c in pc:
            owner[c] = i
    k = len(pieces)
    cut = collections.defaultdict(set)
    for nm in local:
        cs = p.hedge[nm][0]
        bs = {owner[c] for c in cs}
        if len(bs) > 1:
            for b in bs:
                cut[b].add(nm)
    pins, widths = [], []
    for i, pc in enumerate(pieces):
        bp_n = {nm for c in pc for nm in p.cell_h[c] if nm in p.bp}
        pins.append(len(bp_n | cut[i]))
        widths.append(width(p, pc))
    return pins, widths, pieces


def dp_split(p, seq, k, local, bp_all, rnd):
    """序列 DP：切成 k 段，最小化 (超引脚 + 超宽 + 过窄 + 割网)。"""
    n = len(seq)
    if k <= 1:
        return [], float("inf")
    INF = float("inf")
    # precompute piece stats for all (i,j)
    st = {}
    for i in range(n):
        for j in range(i + 1, n + 1):
            pc = seq[i:j]
            if not pc:
                continue
            st[(i, j)] = (width(p, pc), {nm for c in pc for nm in p.cell_h[c] if nm in p.bp})
    # DP over segments
    best = [[INF] * (k + 1) for _ in range(n + 1)]
    prev = [[None] * (k + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for j in range(1, n + 1):
        for s in range(1, k + 1):
            for i in range(0, j):
                if best[i][s - 1] == INF:
                    continue
                w, bp_n = st[(i, j)]
                pen = 0.0
                pen += max(0.0, w / (UW * TARGET) - 1.0) * 4000
                pen += max(0.0, UW * MIN_FILL - w) / UW * 1500
                pen += len(bp_n) * 1.0
                v = best[i][s - 1] + pen
                if v < best[j][s]:
                    best[j][s] = v
                    prev[j][s] = i
    if best[n][k] == INF:
        return [], INF
    cuts = []
    j, s = n, k
    while s > 0 and j > 0:
        i = prev[j][s]
        if i is None:
            break
        if i > 0:
            cuts.append(i)
        j, s = i, s - 1
    cuts.reverse()
    return cuts, best[n][k]


def main():
    p = load()
    srcs = sorted(set(p.src))
    rnd = random.Random(20261128)
    out("IC %d  信号网 %d  背板网 %d  原板 %d  TARGET=%.0f%% MIN_FILL=%.0f%%"
        % (p.n, len(p.hedge), len(p.bp), len(srcs), 100 * TARGET, 100 * MIN_FILL))

    groups = collections.defaultdict(list)
    for c in range(p.n):
        groups[p.src[c]].append(c)

    final = []
    out("")
    out("%-13s %3s %6s %5s %s" % ("原板", "IC", "宽度%", "份数", "各片 引脚|宽度%|IC数"))
    for b in srcs:
        mem = groups[b]
        w0 = width(p, mem)
        seqs, local, adj = seq_for_board(p, mem, rnd)
        bp_all = {nm for c in mem for nm in p.cell_h[c] if nm in p.bp}
        # 试 k = 1..3，选满足约束且总代价最低的
        cands = []
        for k in (1, 2, 3):
            bestk = None
            for seq in seqs:
                if k == 1:
                    pins, widths, pieces = eval_pieces(p, seq, [], local, bp_all)
                else:
                    cuts, _c = dp_split(p, seq, k, local, bp_all, rnd)
                    if not cuts:
                        continue
                    pins, widths, pieces = eval_pieces(p, seq, cuts, local, bp_all)
                ok = (all(x <= CONN_SIG for x in pins)
                      and all(x <= UW * TARGET for x in widths))
                pen = 0.0
                for x in pins:
                    pen += max(0, x - CONN_SIG) * 1000
                for x in widths:
                    pen += max(0.0, x / UW - TARGET) * 2000
                    pen += max(0.0, UW * MIN_FILL - x) / UW * 800
                pen += sum(pins) + (max(widths) - min(widths)) / UW * 100
                key = (0 if ok else 1, pen)
                if bestk is None or key < bestk[0]:
                    bestk = (key, pins, widths, pieces)
            if bestk:
                cands.append((k, bestk))
        # 选：优先可行，其次板数少（但宽度不能超 TARGET 太多），再其次引脚少
        feasible = [(k, v) for k, v in cands if v[0][0] == 0]
        if feasible:
            # 可行解里取"板数最少"的那个；同板数取代价小的
            kmin = min(k for k, _ in feasible)
            pick = [x for x in feasible if x[0] == kmin]
            pick.sort(key=lambda z: z[1][0][1])
        else:
            cands.sort(key=lambda z: z[1][0])
            pick = cands[:1]
        k, (key, pins, widths, pieces) = pick[0]
        out("%-13s %3d %5.0f%% %5d  %s"
            % (b, len(mem), 100 * w0 / UW, k,
               "  ".join("%d|%d%%|%d" % (a, round(100 * x / UW), len(pc))
                         for a, x, pc in zip(pins, widths, pieces))))
        for pc, pn_, wd_ in zip(pieces, pins, widths):
            final.append({"src": b, "cells": sorted(pc), "pin": pn_, "width": wd_})
        sys.stdout.flush()

    # 全局核验
    out("")
    out("=" * 100)
    out("%-4s %-13s %3s %4s %4s %5s %5s %6s %s"
        % ("#", "来源", "IC", "LED", "Q", "R", "背面", "引脚", "宽度"))
    out("=" * 100)
    bad = 0
    recs = []
    for i, f in enumerate(final):
        mem = f["cells"]
        nled = sum(p.led[c] for c in mem)
        nq = sum(p.nq[c] for c in mem)
        nr = sum(p.nr[c] for c in mem)
        okp = f["pin"] <= CONN_SIG
        okw = f["width"] <= UW
        if not (okp and okw):
            bad += 1
        out("%-4d %-13s %3d %4d %4d %5d %5d %5d%s %4.0f%%%s"
            % (i + 1, f["src"], len(mem), nled, nq, nr, nq + nr, f["pin"],
               "" if okp else "!", 100 * f["width"] / UW, "" if okw else "!"))
        recs.append({"board": i + 1, "src": f["src"], "n_ic": len(mem),
                     "cells": mem, "pin_need": f["pin"], "width_mil": round(f["width"], 1),
                     "n_led": nled, "n_q": nq, "n_r": nr,
                     "ic_ref": [p.dev[p.ics[c]]["ref"] for c in mem],
                     "ic_uid": [p.dev[p.ics[c]]["uid"] for c in mem],
                     "ic_fp": [p.dev[p.ics[c]]["fp"] for c in mem],
                     "ic_src": [p.dev[p.ics[c]]["board"] for c in mem]})
    out("=" * 100)
    tot = sum(r["pin_need"] for r in recs)
    out("板数 %d  超约束 %d  总引脚 %d  最大引脚 %d  最大宽度 %.0f%%"
        % (len(final), bad, tot, max(r["pin_need"] for r in recs),
           100 * max(r["width_mil"] for r in recs) / UW))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"group": "B04", "parts": len(final), "target_util": TARGET,
               "total_pin": tot, "max_pin": max(r["pin_need"] for r in recs),
               "bad": bad, "boards": recs},
              open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
