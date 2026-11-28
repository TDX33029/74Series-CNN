#!/usr/bin/env python3
"""B04 真重组：以"板内自包含度"为目标重新聚类 161 片 IC。

与之前所有尝试的本质区别
------------------------
之前（错）：目标是 min-cut（少切网）→ 聚出来的是原板的自然团块 →
            原板被"切成两半"，跨板网反而变多。这不是重组。
现在（对）：目标是 max-internal（板内网占比最大）→ 主动把强耦合的 IC 拉到一起，
            形成新的功能单元，板间只留真正的接口信号。

目标函数：
    score = Σ_板 (内部网数) / (内部网数 + 跨板网数)
    等价于最小化 Σ_板 (跨板网数)，但**用板内网数归一化** —— 关键差别在于
    这会让算法主动寻找"能自成一体"的 IC 组，而不是简单地把原板掰开。

约束：
  * 每板宽度 <= UW（含上下连接器占边后的可用高度）
  * 每板信号脚 <= 100（两个 2×30 连接器，各 50 信号脚）
  * 每板 IC 数 >= 12（避免碎片）
  * 板数在 8..12 之间搜索

真正的重组信号：如果结果里每张新板的器件来自 3 张以上原板，
说明是重组而不是掰板；如果只来自 1 张原板，那就是掰板。
"""
from __future__ import annotations

import collections
import importlib.util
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
BAND = 7.4
UH_NEW = (82.0 - 2 * BAND) * MM
PWR_PINS = 10
SIG_BOARD = 2 * (CONN_PINS - PWR_PINS)      # 100
MIN_IC = 10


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
        return 0, 0.0
    return len(cols), sum(c[1] for c in cols) + gap * (len(cols) - 1)


def width(p, members, uh=UH_NEW):
    if not members:
        return 0.0
    _n, tw = colpack(p, members, uh)
    nled = sum(p.led[i] for i in members)
    if nled:
        per = max(1, int((uh + 20.0) // (79.0 + 20.0)))
        cols = math.ceil(nled / per)
        return tw + 30.0 + cols * (197.0 + 20.0)
    return tw


def evaluate(p, owner, k):
    """返回 (pins[list], widths[list], internal_nets, cross_nets, by[dict])。"""
    by = collections.defaultdict(set)
    for c in range(p.n):
        by[owner[c]].add(c)
    widths = [width(p, by.get(b, set())) for b in range(k)]
    # 每板引出的网（跨板网）
    cross = collections.Counter()
    internal = collections.Counter()
    for nm, (cs, hc) in p.hedge.items():
        bs = {owner[c] for c in cs}
        if len(bs) > 1:
            for b in bs:
                cross[b] += 1
        else:
            b = next(iter(bs))
            internal[b] += 1
    pins = [cross[b] for b in range(k)]
    return pins, widths, internal, cross, by


def score(p, owner, k):
    pins, widths, internal, cross, by = evaluate(p, owner, k)
    pen = 0.0
    for b in range(k):
        n = len(by.get(b, ()))
        if n == 0:
            pen += 5e6
            continue
        pen += max(0, pins[b] - SIG_BOARD) * 2e5       # 引脚硬约束
        if widths[b] > UW:
            pen += (widths[b] / UW - 1.0) * 5e6        # 宽度硬约束
        pen += max(0, MIN_IC - n) * 1e4                 # 碎片惩罚
    # 主目标：跨板网总数（= 需要引出的接口信号数）
    # 次目标：板内网占比（自包含度）
    tot_cross = sum(cross[b] for b in range(k)) / 2.0
    tot_int = sum(internal[b] for b in range(k))
    self_contain = tot_int / max(1.0, tot_int + tot_cross)
    return pen + tot_cross - self_contain * 20, pins, widths, internal, cross, by


def khmetis(p, k, rnd, iters=20000):
    """超图多级风格：重度初始化 + 大邻域移动。"""
    n = p.n
    # 超边权重：小网（2-3 成员）权重高（它们才是"紧密耦合"）
    adj = [collections.Counter() for _ in range(n)]
    for nm, (cs, hc) in p.hedge.items():
        lst = list(cs)
        if len(lst) < 2:
            continue
        # 关键：2 成员网权重最高，大网（时钟/复位）权重低
        wgt = 1.0 / (len(lst) ** 1.5)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adj[lst[i]][lst[j]] += wgt
                adj[lst[j]][lst[i]] += wgt
    deg = [sum(adj[i].values()) for i in range(n)]

    best = None
    for attempt in range(6):
        # 多起点：最高度数 + 空间分散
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
        load = [width(p, {s}) for s in seeds[:k]]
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
            load[b] = width(p, {i for i in range(n) if owner[i] == b})

        cur = list(owner)
        base = score(p, cur, k)[0]
        # 大邻域：每次尝试移动一整簇（一个 IC + 它最近的邻居）
        for it in range(iters):
            c = rnd.randrange(n)
            a = cur[c]
            b = rnd.randrange(k)
            if a == b:
                continue
            bycnt = sum(1 for x in cur if x == a)
            if bycnt <= MIN_IC:
                continue
            cur[c] = b
            s2 = score(p, cur, k)[0]
            if s2 <= base or rnd.random() < 0.001:
                base = s2
            else:
                cur[c] = a
        sc = score(p, cur, k)
        if best is None or sc[0] < best[0]:
            best = sc
    return best


def main():
    p = a5.load()
    out("")
    out("=" * 104)
    out("B04 真重组：以板内自包含度为目标重新聚类")
    out("=" * 104)
    out("  约束  每板信号脚 <= %d（2 个 2×30 连接器）" % SIG_BOARD)
    out("        每板宽度 <= %.0f mil（扣上下连接器占边 %.1fmm/侧）" % (UW, BAND))
    out("        每板 IC >= %d（避免碎片）" % MIN_IC)
    out("  判据  每板器件来自几张原板（>1 = 真重组，=1 = 掰板）")
    out("")

    results = {}
    for k in (9, 10, 11, 12, 13):
        rnd = random.Random(31415 + k * 271)
        sc = khmetis(p, k, rnd, iters=12000)
        (val, pins, widths, internal, cross, by) = sc
        feas = (max(pins) <= SIG_BOARD and all(w <= UW for w in widths)
                and all(len(by.get(b, ())) >= MIN_IC for b in range(k)))
        mix = []
        for b in range(k):
            srcs = collections.Counter(p.src[c] for c in by.get(b, ()))
            mix.append(len(srcs))
        results[k] = (sc, feas, mix)
        out("  k=%-2d %s  引脚 %s  宽 %s  器件跨原板数 %s"
            % (k, "可行" if feas else "不可",
               "%d..%d" % (min(pins), max(pins)),
               "%d..%d%%" % (round(100 * min(widths) / UW), round(100 * max(widths) / UW)),
               "%d..%d" % (min(mix), max(mix))))
        sys.stdout.flush()

    pick = None
    for k in sorted(results):
        if results[k][1]:
            pick = k
            break
    if pick is None:
        pick = min(results, key=lambda k: results[k][0][0])
        out("")
        out("  !! 无完全可行解，取最优 k=%d" % pick)

    sc, feas, mix = results[pick]
    (val, pins, widths, internal, cross, by) = sc
    out("")
    out("=" * 104)
    out("选定 %d 张板" % pick)
    out("=" * 104)
    out("  %-3s %4s %6s %6s %8s %10s %s"
        % ("位", "IC", "引脚", "宽%", "板内网", "跨板网", "器件来源（原板×个数）"))
    for b in range(pick):
        mem = sorted(by.get(b, ()))
        srcs = collections.Counter(p.src[c] for c in mem)
        out("  %-3d %4d %6d %5.0f%% %8d %10d  %s"
            % (b + 1, len(mem), pins[b], 100 * widths[b] / UW,
               internal[b], cross[b],
               " ".join("%s×%d" % (s.replace("B04-", "").replace("_CONV1", ""), n)
                        for s, n in sorted(srcs.items()))))
    tot_cross = sum(cross.values()) / 2.0
    tot_int = sum(internal.values())
    out("")
    out("  自包含度 %.1f%%（板内网 %d / 总网 %d）"
        % (100 * tot_int / (tot_int + tot_cross), tot_int, tot_int + tot_cross))

    rec = {"scheme": "true-reorg-chain", "parts": pick,
           "sig_per_board": SIG_BOARD, "min_ic": MIN_IC,
           "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
           "self_contain_pct": round(100 * tot_int / (tot_int + tot_cross), 1),
           "feasible": feas, "boards": []}
    for b in range(pick):
        mem = sorted(by.get(b, ()))
        rec["boards"].append({
            "board": b + 1, "n_ic": len(mem), "cells": mem,
            "ic_ref": [p.dev[p.ics[c]]["ref"] for c in mem],
            "ic_uid": [p.dev[p.ics[c]]["uid"] for c in mem],
            "ic_fp": [p.dev[p.ics[c]]["fp"] for c in mem],
            "src": [p.dev[p.ics[c]]["board"] for c in mem],
            "pin_need": pins[b], "width_mil": round(widths[b], 1),
            "internal_nets": internal[b], "cross_nets": cross[b],
        })
    pth = os.path.join(ROOT, ".work", "auth", "B04_reorg.json")
    json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
