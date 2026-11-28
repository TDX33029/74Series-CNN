#!/usr/bin/env python3
"""链式拓扑可行性判定：切成 k 块后，接缝最大割网能做到多小。

为什么必须这么算（纠正前面的错误）：
  * IC 级 cutwidth 不是接缝下界。板上可以装下"内部前缀割很高"的区间，
    只要块与块之间的接缝割低就行。
  * 所以正确做法：先把 161 片 IC 排成一个**好序列**（让割曲线整体低），
    再用 DP 选 k-1 个切点，最小化「最大接缝割」，同时满足每块宽度 <= 1 板。

接缝容量对照：
  每侧 1 组排针+排母（60pin）=> 50 信号脚/接缝
  每侧 2 组               => 100 信号脚/接缝
  每侧 3 组               => 150 信号脚/接缝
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
BAND = 7.4
UH_NEW = (82.0 - 2 * BAND) * MM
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


def main():
    p = a5.load()
    n = p.n
    pad = [pad_of(p.dev[gi]["fp"]) for gi in p.ics]
    led = p.led

    nets = [(frozenset(cs)) for nm, (cs, hc) in p.hedge.items()]
    cellnets = [[] for _ in range(n)]
    for i, cs in enumerate(nets):
        for c in cs:
            cellnets[c].append(i)

    def width_of(members):
        items = []
        for i in members:
            w, h = pad[i]
            cw, ch = (h, w) if h <= w else (w, h)
            items.append((ch, cw))
        items.sort(key=lambda z: -z[0])
        cols = []
        for ch, cw in items:
            for c in cols:
                if c[0] + GAP + ch <= UH_NEW + 1e-9:
                    c[0] += GAP + ch
                    c[1] = max(c[1], cw)
                    break
            else:
                cols.append([ch, cw])
        if not cols:
            return 0.0
        tw = sum(c[1] for c in cols) + GAP * (len(cols) - 1)
        nl = sum(led[i] for i in members)
        if nl:
            per = max(1, int((UH_NEW + LED_GAP) // (LED_H + LED_GAP)))
            tw += GAP + math.ceil(nl / per) * (LED_W + LED_GAP)
        return tw

    def prefix_cuts(order):
        pos = [0] * n
        for i, c in enumerate(order):
            pos[c] = i
        d = [0] * (n + 1)
        for cs in nets:
            if len(cs) < 2:
                continue
            lo = min(pos[c] for c in cs)
            hi = max(pos[c] for c in cs)
            if hi > lo:
                d[lo] += 1
                d[hi] -= 1
        cuts = [0] * (n + 1)
        cur = 0
        for i in range(n):
            cur += d[i]
            cuts[i + 1] = cur          # cuts[i] = 前缀 order[:i] 的割网数
        return cuts

    # ---------- 1) 构造好序列：贪心 + 局部搜索（目标 = 割曲线整体低） ----------
    adjw = [collections.Counter() for _ in range(n)]
    for cs in nets:
        lst = list(cs)
        if len(lst) < 2:
            continue
        w = 1.0 / (len(lst) ** 1.5)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adjw[lst[i]][lst[j]] += w
                adjw[lst[j]][lst[i]] += w
    deg = [sum(adjw[i].values()) for i in range(n)]

    def greedy_order(start):
        order, seen = [start], {start}
        while len(order) < n:
            cand = [c for c in range(n) if c not in seen]
            cand.sort(key=lambda c: (-sum(adjw[c][x] for x in seen), -deg[c]))
            order.append(cand[0])
            seen.add(cand[0])
        return order

    def soft_cost(order):
        """软目标：Σ exp(cut/40)，压整体而不是只压峰值。"""
        cuts = prefix_cuts(order)
        return sum(math.exp(c / 40.0) for c in cuts[1:-1])

    rnd = random.Random(20261128)
    best_order, best_c = None, None
    for s in range(min(n, 60)):
        o = greedy_order(s)
        c = soft_cost(o)
        if best_c is None or c < best_c:
            best_order, best_c = o, c
    out("贪心最优软代价 %.1f" % best_c)

    # 局部搜索：相邻交换 + 块移动
    o = best_order[:]
    cur = best_c
    for it in range(14000):
        if rnd.random() < 0.6:
            i = rnd.randrange(n)
            j = min(n - 1, max(0, i + rnd.randint(-6, 6)))
            if i == j:
                continue
            o2 = o[:]
            o2[i], o2[j] = o2[j], o2[i]
        else:
            i = rnd.randrange(n)
            j = rnd.randrange(n)
            if i == j:
                continue
            blk = o[i]
            o2 = o[:]
            o2.pop(i)
            o2.insert(j, blk)
        c2 = soft_cost(o2)
        if c2 <= cur:
            o, cur = o2, c2
    order = o
    cuts = prefix_cuts(order)
    out("局部搜索后软代价 %.1f   割曲线 最大 %d  中位 %d"
        % (cur, max(cuts[1:-1]), sorted(cuts[1:-1])[n // 2]))

    # ---------- 2) 对每个 k 做 DP：最小化最大接缝割 ----------
    wpre = [0.0] * (n + 1)
    for i, c in enumerate(order):
        wpre[i + 1] = wpre[i] + pad[c][1]       # 粗估：用列宽累加（下面用真实装箱校正）
    # 真实宽度表（区间长度大时全算太贵，只在候选区间上算）
    wcache = {}

    def wseg(i, j):
        key = (i, j)
        if key not in wcache:
            wcache[key] = width_of(order[i:j])
        return wcache[key]

    out("")
    out("=" * 100)
    out("切成 k 块：最大接缝割 vs 接缝容量")
    out("=" * 100)
    out("  %-3s %10s %10s %8s %s" % ("k", "最大接缝割", "最大宽度%", "总割", "需要每侧几组排针(50脚/组)"))
    results = {}
    for k in range(7, 15):
        # DP：minimize max(seam cut), 约束每块宽度<=UW
        INF = 10 ** 9
        # dp[b][j] = (maxseam, sumseam) 最小，覆盖 order[:j] 用 b 块
        dp = [[(INF, INF)] * (n + 1) for _ in range(k + 1)]
        par = [[None] * (n + 1) for _ in range(k + 1)]
        dp[0][0] = (0, 0)
        for b in range(1, k + 1):
            for j in range(1, n + 1):
                for i in range(b - 1, j):
                    if dp[b - 1][i][0] >= INF:
                        continue
                    if wseg(i, j) > UW:
                        continue
                    seam = cuts[i] if i > 0 else 0
                    m = max(dp[b - 1][i][0], seam)
                    s = dp[b - 1][i][1] + seam
                    if (m, s) < dp[b][j]:
                        dp[b][j] = (m, s)
                        par[b][j] = i
        if dp[k][n][0] >= INF:
            out("  %-3d %10s" % (k, "无解(宽度)"))
            continue
        # 回溯
        bounds = []
        j, b = n, k
        while b > 0:
            i = par[b][j]
            bounds.append((i, j))
            j, b = i, b - 1
        bounds.reverse()
        ws = [wseg(i, j) for i, j in bounds]
        seams = [cuts[i] for i, j in bounds[1:]] if False else [cuts[i] for i, j in bounds[:-1]]
        maxs = dp[k][n][0]
        need = math.ceil(maxs / 50)
        out("  %-3d %10d %9.0f%% %8d %d 组"
            % (k, maxs, 100 * max(ws) / UW, dp[k][n][1], need))
        results[k] = {"max_seam": maxs, "widths": [round(100 * w / UW, 1) for w in ws],
                      "sum_seam": dp[k][n][1], "pairs_needed": need,
                      "bounds": bounds}
        sys.stdout.flush()

    out("")
    out("=" * 100)
    out("结论")
    out("=" * 100)
    for k in sorted(results):
        r = results[k]
        out("  k=%-2d 最大接缝 %3d 脚 -> 每侧需 %d 组排针排母（%d 脚容量）  最大宽度 %.0f%%"
            % (k, r["max_seam"], r["pairs_needed"],
               r["pairs_needed"] * 50, max(r["widths"])))

    pth = os.path.join(ROOT, ".work", "auth", "B04_seam_capacity.json")
    json.dump({"results": {str(k): {"max_seam": v["max_seam"],
                                    "pairs_needed": v["pairs_needed"],
                                    "widths": v["widths"],
                                    "sum_seam": v["sum_seam"]}
                           for k, v in results.items()},
               "order": order},
              open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
