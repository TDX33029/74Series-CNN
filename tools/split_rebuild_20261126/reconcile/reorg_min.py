#!/usr/bin/env python3
"""B04 真重组 · 7 张板（面积下界，焊盘包络口径，链式 2×30 SMD）。

已确认的物理事实
----------------
* 焊盘包络口径：全组 161 片 IC 总宽 23927~25147 mil（gap 10~30）= **6.52~6.85 板宽**
  => 理论最少 **7 张板**（扣掉上下连接器占边后）。
    含 7 张板时平均占用约 93%，这是必须接受的密度。
* 六层**全部是信号层**，每层铺铜（GND/+5V 交替），孤岛用过孔连到对应网络。
  => 电源不占信号层，6 层都可用于布线。
* 每板上下各一组 YXY-PZ2.54-2X30PIN-SMT（排针+排母）
  每连接器 60 脚 - 10 电源 = 50 信号脚
  **硬约束：单个连接器 <= 50**（上行网+穿板网，或下行网+穿板网）

代价权衡
--------
7 板是面积下界，代价是：
  * 平均宽度占用 ~93%（最紧的板会接近 100%）
  * 单连接器 50 脚很紧，链序必须精心优化
若 7 板算不出可行解，退到 8 板。
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import math
import os
import random
import re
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
BAND = 7.4
UH_NEW = (82.0 - 2 * BAND) * MM
PWR_PINS = 10
SIG_CONN = CONN_PINS - PWR_PINS
MIN_IC = 12
GAP = 20.0
LED_W, LED_H, LED_GAP = 197.0, 79.0, 20.0


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def pad_of(fp):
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
        return LED_W, LED_H
    return 200.0, 100.0


class Q:
    pass


def load():
    p = a5.load()
    q = Q()
    q.dev, q.ics, q.n = p.dev, p.ics, p.n
    q.hedge, q.bp, q.cell_h, q.src = p.hedge, p.bp, p.cell_h, p.src
    q.led, q.nq, q.nr = p.led, p.nq, p.nr
    q.pad = [pad_of(p.dev[gi]["fp"]) for gi in p.ics]
    return q


def colpack(q, members, gap=GAP):
    items = []
    for i in members:
        w, h = q.pad[i]
        cw, ch = (h, w) if h <= w else (w, h)
        items.append((ch, cw))
    items.sort(key=lambda z: -z[0])
    cols = []
    for ch, cw in items:
        for c in cols:
            if c[0] + gap + ch <= UH_NEW + 1e-9:
                c[0] += gap + ch
                c[1] = max(c[1], cw)
                break
        else:
            cols.append([ch, cw])
    if not cols:
        return 0, 0.0
    return len(cols), sum(c[1] for c in cols) + gap * (len(cols) - 1)


def width(q, members):
    if not members:
        return 0.0
    _n, tw = colpack(q, members)
    nled = sum(q.led[i] for i in members)
    if nled:
        per = max(1, int((UH_NEW + LED_GAP) // (LED_H + LED_GAP)))
        cols = math.ceil(nled / per)
        return tw + GAP + cols * (LED_W + LED_GAP)
    return tw


def bill_of_materials(q, owner, k):
    """按顺序给出每板：上行网、下行网、穿板网（用于链序评估需先定序）。"""
    by = collections.defaultdict(set)
    for c in range(q.n):
        by[owner[c]].add(c)
    return by


def chain_load(q, by, order):
    """给定链序，算每板两个连接器的负载（单连接器 <= SIG_CONN）。"""
    k = len(order)
    pos = {b: i for i, b in enumerate(order)}
    # 每条网在链上的位置集合
    netpos = {}
    for nm, (cs, hc) in q.hedge.items():
        ps = sorted({pos[b] for b in range(k) if cs & by.get(b, set())})
        if len(ps) >= 2:
            netpos[nm] = ps
    loads = []      # (up, dn, through)
    for i, b in enumerate(order):
        up, dn = set(), set()
        for nm, ps in netpos.items():
            if ps[0] < i:
                up.add(nm)          # 左侧来的网：必须在上连接器上
            if ps[-1] > i:
                dn.add(nm)          # 右侧去的网：必须在下连接器上
        loads.append((up, dn))
    return loads, netpos


def optimize_chain(q, by, k, rnd, tries=400):
    """贪心 + 2-opt 找链序，使 max(单连接器负载) 最小。"""
    def cost(order):
        loads, _ = chain_load(q, by, order)
        mx = max(max(len(u), len(d)) for u, d in loads)
        tot = sum(len(u) + len(d) for u, d in loads)
        return mx, tot

    # 板间共享网数
    sh = [[0] * k for _ in range(k)]
    for nm, (cs, hc) in q.hedge.items():
        bs = [b for b in range(k) if cs & by.get(b, set())]
        if len(bs) < 2:
            continue
        for a in bs:
            for c in bs:
                if a != c:
                    sh[a][c] += 1

    best = None
    starts = sorted(range(k), key=lambda x: -sum(sh[x]))[:min(6, k)]
    for s in starts:
        order = [s]
        while len(order) < k:
            cur = order[-1]
            order.append(max((x for x in range(k) if x not in order),
                             key=lambda x: sh[cur][x]))
        bc = cost(order)
        improved = True
        while improved:
            improved = False
            for i in range(k):
                for j in range(i + 1, k):
                    o2 = order[:]
                    o2[i], o2[j] = o2[j], o2[i]
                    c2 = cost(o2)
                    if c2 < bc:
                        order, bc = o2, c2
                        improved = True
        if best is None or bc < best[0]:
            best = (bc, order[:])
    return best[1], best[0]


def score(q, owner, k):
    by = bill_of_materials(q, owner, k)
    widths = [width(q, by.get(b, set())) for b in range(k)]
    pen = 0.0
    for b in range(k):
        n = len(by.get(b, ()))
        if n == 0:
            pen += 5e6
            continue
        if widths[b] > UW:
            pen += (widths[b] / UW - 1.0) * 5e6
        pen += max(0, MIN_IC - n) * 1e4
    # 跨板网（重组质量）
    cross = 0
    for nm, (cs, hc) in q.hedge.items():
        bs = set(owner[c] for c in cs)
        if len(bs) > 1:
            cross += 1
    return pen + cross, widths, by, cross


def solve(q, k, rnd, iters, restarts=10):
    n = q.n
    adj = [collections.Counter() for _ in range(n)]
    for nm, (cs, hc) in q.hedge.items():
        lst = list(cs)
        if len(lst) < 2:
            continue
        wgt = 1.0 / (len(lst) ** 1.5)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adj[lst[i]][lst[j]] += wgt
                adj[lst[j]][lst[i]] += wgt
    deg = [sum(adj[i].values()) for i in range(n)]
    best = None
    for _r in range(restarts):
        order = sorted(range(n), key=lambda i: -deg[i])
        seeds = []
        for c in order:
            if len(seeds) >= k:
                break
            if all(adj[c][s] == 0 for s in seeds):
                seeds.append(c)
        for c in order:
            if len(seeds) >= k:
                break
            if c not in seeds:
                seeds.append(c)
        owner = [-1] * n
        for i, s in enumerate(seeds[:k]):
            owner[s] = i
        load = [width(q, {s}) for s in seeds[:k]]
        left = [i for i in range(n) if owner[i] < 0]
        while left:
            b = min(range(k), key=lambda x: load[x])
            bestc, bs = None, None
            for c in left:
                s = sum(adj[c][j] for j in range(n) if owner[j] == b)
                sc = (-s, -deg[c])
                if bs is None or sc < bs:
                    bs, bestc = sc, c
            owner[bestc] = b
            left = [x for x in left if x != bestc]
            load[b] = width(q, {i for i in range(n) if owner[i] == b})
        cur = list(owner)
        base = score(q, cur, k)[0]
        for _ in range(iters):
            c = rnd.randrange(n)
            a, b = cur[c], rnd.randrange(k)
            if a == b:
                continue
            if sum(1 for x in cur if x == a) <= MIN_IC:
                continue
            cur[c] = b
            s2 = score(q, cur, k)[0]
            if s2 <= base or rnd.random() < 0.0008:
                base = s2
            else:
                cur[c] = a
        # 链序优化并入评分
        _v, widths, by, cross = score(q, cur, k)
        order, (mx, tot) = optimize_chain(q, by, k, rnd)
        pen = 0.0
        for b in range(k):
            if widths[b] > UW:
                pen += (widths[b] / UW - 1.0) * 5e6
            if len(by.get(b, ())) < MIN_IC:
                pen += 1e4 * (MIN_IC - len(by.get(b, ())))
        pen += max(0, mx - SIG_CONN) * 2e5
        val = pen + cross + mx * 10 + tot
        if best is None or val < best[0]:
            best = (val, list(cur), widths, by, cross, order, mx, tot)
    return best


def main():
    q = load()
    out("")
    out("=" * 106)
    out("B04 真重组 · 7 张板（面积下界 · 焊盘包络 · 链式 2×30 SMD）")
    out("=" * 106)
    out("  面积下界  161 片 IC 总宽 %.0f mil = %.2f 板宽 => 最少 7 张"
        % (width(q, list(range(q.n))), width(q, list(range(q.n))) / UW))
    out("  层结构    六层**全部信号层**，每层铺铜 GND/+5V 交替，孤岛过孔互联")
    out("  连接器    每板上下各一组 YXY-PZ2.54-2X30PIN-SMT（排针+排母）")
    out("            60 脚 - %d 电源 = %d 信号脚/连接器" % (PWR_PINS, SIG_CONN))
    out("  占边      %.1fmm/侧 => IC 可用高 %.1fmm = %.0f mil" % (BAND, 82 - 2 * BAND, UH_NEW))
    out("")

    rnd = random.Random(20261128)
    for K in (7, 8):
        out("-" * 106)
        out("尝试 %d 张板" % K)
        out("-" * 106)
        best = solve(q, K, rnd, iters=9000, restarts=8)
        (val, owner, widths, by, cross, order, mx, tot) = best
        feas = (all(w <= UW for w in widths) and mx <= SIG_CONN
                and all(len(by.get(b, ())) >= MIN_IC for b in range(K)))
        out("  %s  单连接器最大负载 %d/%d  宽度 %s  跨板网 %d"
            % ("可行" if feas else "不可行", mx, SIG_CONN,
               " ".join("%.0f%%" % (100 * w / UW) for w in widths), cross))
        if feas:
            out("")
            out("  " + "=" * 100)
            out("  ** %d 张板可行 **" % K)
            out("  " + "=" * 100)
            out("")
            out("  %-4s %4s %5s %5s %7s %7s %8s  %s"
                % ("链位", "IC", "LED", "Q/R", "上载", "下载", "宽%", "器件来源"))
            pos = {b: i for i, b in enumerate(order)}
            loads, netpos = chain_load(q, by, order)
            for i, b in enumerate(order):
                mem = sorted(by[b])
                srcs = collections.Counter(q.src[c] for c in mem)
                up, dn = loads[i]
                out("  %-4d %4d %5d %5d %6d%s %6d%s %6.0f%%  %s"
                    % (i + 1, len(mem), sum(q.led[c] for c in mem),
                       sum(q.nq[c] + q.nr[c] for c in mem),
                       len(up), "" if len(up) <= SIG_CONN else "!",
                       len(dn), "" if len(dn) <= SIG_CONN else "!",
                       100 * widths[b] / UW,
                       " ".join("%s×%d" % (s.replace("B04-", "").replace("_CONV1", ""), n)
                                for s, n in sorted(srcs.items()))))
            out("")
            out("  链序: %s" % " -> ".join("板%d" % (x + 1) for x in order))
            out("  最大宽度 %.0f%%   最大单连接器负载 %d/%d"
                % (100 * max(widths) / UW, mx, SIG_CONN))

            rec = {"scheme": "true-reorg-chain-%d" % K, "parts": K,
                   "connector": {"device": "YXY-PZ2.54-2X30PIN-SMT",
                                 "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
                                 "pins": CONN_PINS, "length_mm": 30 * 2.54},
                   "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
                   "pwr_pins_per_conn": PWR_PINS, "sig_per_conn": SIG_CONN,
                   "stackup": "6-layer all-signal, alternate GND/+5V pour, island via stitching",
                   "placement_basis": "pad-envelope (LS)",
                   "max_single_conn_load": mx,
                   "max_width_pct": round(100 * max(widths) / UW, 1),
                   "cross_nets": cross,
                   "chain_order": [x + 1 for x in order],
                   "boards": []}
            for i, b in enumerate(order):
                mem = sorted(by[b])
                up, dn = loads[i]
                rec["boards"].append({
                    "board": b + 1, "chain_pos": i + 1,
                    "n_ic": len(mem), "cells": mem,
                    "ic_ref": [q.dev[q.ics[c]]["ref"] for c in mem],
                    "ic_uid": [q.dev[q.ics[c]]["uid"] for c in mem],
                    "ic_fp": [q.dev[q.ics[c]]["fp"] for c in mem],
                    "src": [q.dev[q.ics[c]]["board"] for c in mem],
                    "src_mix": dict(collections.Counter(q.src[c] for c in mem)),
                    "n_led": sum(q.led[c] for c in mem),
                    "n_q": sum(q.nq[c] for c in mem),
                    "n_r": sum(q.nr[c] for c in mem),
                    "width_mil": round(widths[b], 1),
                    "width_pct": round(100 * widths[b] / UW, 1),
                    "up_nets": len(up), "dn_nets": len(dn),
                    "up_net_list": sorted(up), "dn_net_list": sorted(dn),
                })
            pth = os.path.join(ROOT, ".work", "auth", "B04_reorg%d.json" % K)
            json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
                      ensure_ascii=False, indent=1)
            out("")
            out("  -> %s" % pth)
            return 0
        out("")
    out("7 和 8 张都不可行，需要 9+ 张")
    return 1


if __name__ == "__main__":
    sys.exit(main())
