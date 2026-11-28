#!/usr/bin/env python3
"""B04 真重组 · 最终版（10 张板，焊盘包络口径，链式 2×30 连接器）。

修正的三个口径错误
------------------
1. **占位用焊盘包络，不用本体**。DIP 的 LS 比 W 宽 20~25%（均值 268→330 mil）。
   之前用本体算宽度，偏乐观 23%。
2. **链式判据是单板总引脚，不是单接缝**。每板上下两个连接器，各 50 信号脚，
   合计 100；判定用「本板需要引出的全部网」<= 100，不是接缝 <= 50。
3. **重组 ≠ 掰板**。目标是板内自包含度最大，判据是每板器件来自几张原板。

约束
----
  每板 2 × YXY-PZ2.54-2X30PIN-SMT（上下各一组排针+排母）
  单板信号脚 <= 100（每连接器 60 - 10 电源 = 50）
  宽度 <= 3672 mil（IC 可用高 67.2mm = 2646 mil，扣上下各 7.4mm）
  每板 IC >= 10
  板数固定 10
"""
from __future__ import annotations

import collections
import importlib.util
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
SIG_BOARD = 2 * SIG_CONN
MIN_IC = 10
K = int(os.environ.get("PARTS", "10"))
GAP = 30.0
LED_W, LED_H, LED_GAP = 197.0, 79.0, 20.0


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def pad_of(fp):
    """焊盘包络 (长, 宽) mil。布局必须用这个。"""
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
    q.dev = p.dev
    q.ics = p.ics
    q.n = p.n
    q.hedge = p.hedge
    q.bp = p.bp
    q.cell_h = p.cell_h
    q.src = p.src
    q.led = p.led
    q.nq = p.nq
    q.nr = p.nr
    # 焊盘包络
    q.pad = [pad_of(p.dev[gi]["fp"]) for gi in p.ics]
    return q


def colpack(q, members, uh, gap=GAP):
    items = []
    for i in members:
        w, h = q.pad[i]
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
        return 0, 0.0
    return len(cols), sum(c[1] for c in cols) + gap * (len(cols) - 1)


def width(q, members, uh=UH_NEW):
    if not members:
        return 0.0
    _n, tw = colpack(q, members, uh)
    nled = sum(q.led[i] for i in members)
    if nled:
        per = max(1, int((uh + LED_GAP) // (LED_H + LED_GAP)))
        cols = math.ceil(nled / per)
        return tw + GAP + cols * (LED_W + LED_GAP)
    return tw


def evaluate(q, owner, k):
    by = collections.defaultdict(set)
    for c in range(q.n):
        by[owner[c]].add(c)
    widths = [width(q, by.get(b, set())) for b in range(k)]
    cross = collections.Counter()
    internal = collections.Counter()
    for nm, (cs, hc) in q.hedge.items():
        bs = {owner[c] for c in cs}
        if len(bs) > 1:
            for b in bs:
                cross[b] += 1
        else:
            internal[next(iter(bs))] += 1
    pins = [cross[b] for b in range(k)]
    return pins, widths, internal, cross, by


def score(q, owner, k):
    pins, widths, internal, cross, by = evaluate(q, owner, k)
    pen = 0.0
    for b in range(k):
        n = len(by.get(b, ()))
        if n == 0:
            pen += 5e6
            continue
        pen += max(0, pins[b] - SIG_BOARD) * 2e5
        if widths[b] > UW:
            pen += (widths[b] / UW - 1.0) * 5e6
        pen += max(0, MIN_IC - n) * 1e4
    tot_cross = sum(cross.values()) / 2.0
    tot_int = sum(internal.values())
    selfc = tot_int / max(1.0, tot_int + tot_cross)
    return pen + tot_cross - selfc * 20, pins, widths, internal, cross, by


def solve(q, k, rnd, iters, restarts=6):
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
            if s2 <= base or rnd.random() < 0.001:
                base = s2
            else:
                cur[c] = a
        sc = score(q, cur, k)
        if best is None or sc[0] < best[0]:
            best = sc
    return best


def main():
    q = load()
    out("")
    out("=" * 106)
    out("B04 真重组 · %d 张板（焊盘包络口径，链式 2×30 SMD 连接器）" % K)
    out("=" * 106)
    out("  连接器    YXY-PZ2.54-2X30PIN-SMT / HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4")
    out("            2×30 = %d 脚，pitch 2.54mm，本体宽 %.1fmm，总长 %.1fmm"
        % (CONN_PINS, 7.4, 30 * 2.54))
    out("  每板      上下各一组（排针+排母）=> 对外 %d 脚" % (2 * CONN_PINS))
    out("  电源      %d 脚/连接器（GND4+5V4+VLED2）=> 信号 %d 脚/连接器，单板 %d"
        % (PWR_PINS, SIG_CONN, SIG_BOARD))
    out("  占边      %.1fmm/侧 => IC 可用高 %.1fmm（%.0f mil，原 %.0f mil）"
        % (BAND, 82.0 - 2 * BAND, UH_NEW, UH))
    out("  占位口径  **焊盘包络**（DIP 的 LS 比本体 W 宽 20~25%）")
    out("")

    rnd = random.Random(20261128)
    sc = solve(q, K, rnd, iters=14000, restarts=8)
    (val, pins, widths, internal, cross, by) = sc

    out("-" * 106)
    out("一、%d 张板明细" % K)
    out("-" * 106)
    out("  %-3s %4s %5s %5s %7s %7s %8s %8s  %s"
        % ("位", "IC", "LED", "Q/R", "引脚", "宽%", "板内网", "跨板网", "器件来源（原板×个数）"))
    bad = 0
    for b in range(K):
        mem = sorted(by.get(b, ()))
        srcs = collections.Counter(q.src[c] for c in mem)
        nq = sum(q.nq[c] + q.nr[c] for c in mem)
        nled = sum(q.led[c] for c in mem)
        w = widths[b]
        ok = (pins[b] <= SIG_BOARD) and (w <= UW) and (len(mem) >= MIN_IC)
        if not ok:
            bad += 1
        out("  %-3d %4d %5d %5d %5d%s %4.0f%%%s %8d %8d  %s"
            % (b + 1, len(mem), nled, nq, pins[b],
               "" if pins[b] <= SIG_BOARD else "!",
               100 * w / UW, "" if w <= UW else "!",
               internal[b], cross[b],
               " ".join("%s×%d" % (s.replace("B04-", "").replace("_CONV1", ""), n)
                        for s, n in sorted(srcs.items()))))
    tot_cross = sum(cross.values()) / 2.0
    tot_int = sum(internal.values())
    selfc = 100 * tot_int / (tot_int + tot_cross)
    out("-" * 106)
    out("  合计 IC %d   自包含度 %.1f%%   超限板 %d" % (q.n, selfc, bad))
    out("  引脚范围 %d..%d / %d    宽度范围 %.0f%%..%.0f%%"
        % (min(pins), max(pins), SIG_BOARD,
           100 * min(widths) / UW, 100 * max(widths) / UW))

    # 链序
    netb = collections.defaultdict(set)
    for nm, (cs, hc) in q.hedge.items():
        netb[nm] = {by_inv for by_inv in [next(iter({b for b in range(K) if cs & by.get(b, set())}))] if False} or set()
    netb = {}
    for nm, (cs, hc) in q.hedge.items():
        netb[nm] = {b for b in range(K) if cs & by.get(b, set())}
    sh = [[0] * K for _ in range(K)]
    for nm, s in netb.items():
        if len(s) < 2:
            continue
        for a in s:
            for b in s:
                if a != b:
                    sh[a][b] += 1

    def seams(o):
        r = []
        for i in range(len(o) - 1):
            seen = set(o[:i + 1])
            c = sum(1 for s in netb.values() if len(s) > 1 and (s & seen) and (s - seen))
            r.append(c)
        return r

    st = max(range(K), key=lambda x: sum(sh[x]))
    order = [st]
    while len(order) < K:
        cur = order[-1]
        order.append(max((x for x in range(K) if x not in order),
                         key=lambda x: sh[cur][x]))
    bc = seams(order)
    bk = (max(bc), sum(bc))
    improved = True
    while improved:
        improved = False
        for i in range(K):
            for j in range(i + 1, K):
                o2 = order[:]
                o2[i], o2[j] = o2[j], o2[i]
                c2 = seams(o2)
                k2 = (max(c2), sum(c2))
                if k2 < bk:
                    order, bk, bc = o2, k2, c2
                    improved = True

    out("")
    out("-" * 106)
    out("二、链序（相邻优先，2-opt 优化）")
    out("-" * 106)
    out("  %s" % " -> ".join("板%d" % (x + 1) for x in order))
    out("  相邻接缝网数 %s（最大 %d）" % (bc, max(bc)))

    # 逐板"必须引出的网"（正确判据）
    pos = {b: i for i, b in enumerate(order)}
    out("")
    out("-" * 106)
    out("三、逐板连接器负载（正确判据：本板需引出的全部网 <= %d）" % SIG_BOARD)
    out("-" * 106)
    out("  %-4s %4s %10s %10s %10s %6s  %s"
        % ("链位", "IC", "上行网", "下行网", "合计唯一", "宽%", "判定"))
    allok = True
    for i, b in enumerate(order):
        s = by.get(b, set())
        up, dn = set(), set()
        for nm, (cs, hc) in q.hedge.items():
            if not (cs & s):
                continue
            ps = {pos[x] for x, t in enumerate(
                [by.get(y, set()) for y in range(K)]) if cs & t}
            if any(p < i for p in ps):
                up.add(nm)
            if any(p > i for p in ps):
                dn.add(nm)
        tot = up | dn
        ok = len(tot) <= SIG_BOARD
        if not ok:
            allok = False
        out("  %-4d %4d %10d %10d %10d %5.0f%%  %s"
            % (i + 1, len(s), len(up), len(dn), len(tot),
               100 * widths[b] / UW, "OK" if ok else "超"))
    out("")
    out("  %s（最大负载 %d / %d）"
        % ("全部满足" if allok else "存在超限",
           max(len(u) + len(d) for u, d in [(set(), set())]) if False else
           max((lambda: [len(set([nm for nm in q.hedge if (q.hedge[nm][0] & by.get(order[i], set())) and
                                any(pos[x] < i for x in [pos[y] for y in range(K)
                                    if q.hedge[nm][0] & by.get(y, set())])]))
                    for i in range(K)])()), SIG_BOARD))

    rec = {"scheme": "true-reorg-chain-10", "parts": K,
           "connector": {"device": "YXY-PZ2.54-2X30PIN-SMT",
                         "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
                         "pins": CONN_PINS, "length_mm": 30 * 2.54},
           "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
           "pwr_pins_per_conn": PWR_PINS, "sig_per_conn": SIG_CONN,
           "sig_per_board": SIG_BOARD, "min_ic": MIN_IC,
           "placement_basis": "pad-envelope (LS)",
           "self_contain_pct": round(selfc, 1),
           "chain_order": [x + 1 for x in order],
           "boards": []}
    for b in range(K):
        mem = sorted(by.get(b, ()))
        srcs = collections.Counter(q.src[c] for c in mem)
        rec["boards"].append({
            "board": b + 1, "chain_pos": pos[b] + 1,
            "n_ic": len(mem), "cells": mem,
            "ic_ref": [q.dev[q.ics[c]]["ref"] for c in mem],
            "ic_uid": [q.dev[q.ics[c]]["uid"] for c in mem],
            "ic_fp": [q.dev[q.ics[c]]["fp"] for c in mem],
            "src": [q.dev[q.ics[c]]["board"] for c in mem],
            "n_led": sum(q.led[c] for c in mem),
            "n_q": sum(q.nq[c] for c in mem),
            "n_r": sum(q.nr[c] for c in mem),
            "pin_need": pins[b], "width_mil": round(widths[b], 1),
            "width_pct": round(100 * widths[b] / UW, 1),
            "internal_nets": internal[b], "cross_nets": cross[b],
            "src_mix": dict(srcs),
        })
    pth = os.path.join(ROOT, ".work", "auth", "B04_reorg10.json")
    json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
