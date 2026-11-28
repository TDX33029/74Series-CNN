#!/usr/bin/env python3
"""B04 组按**真实 bbox 几何**重新分配板数（修正 pad-envelope 低估）。

为什么必须重算（实测数据）：
  * 焊盘包络 LS 低估了器件高度：PDIP-28 614→685，PDIP-20_L25.9 311→384.5，
    LED-TH 197×79→290×120（大 47%）。
  * 连接器实际占用 390.5 mil（不是 7.4mm=291），上下各留 410 → 可用高只有 2417。
  * 由此推出硬上限：100mm 宽只能横排 4 列 DIP（4×797+3×20=3248 < 3877），
    每列按高度只放 6 片（6×380+5×20=2380 < 2417）→ **单板正面最多 24 片 DIP**。
    161 片 IC 因此至少要 7 板，叠加 LED（126 片）与混排后 9 板才够。

分配模型（与真实排版一一对应）：
  * 列装箱：DIP 横放（rot=0），列内按高堆叠，列宽 = 列内最宽件，列高 ≤ 可用高。
  * 段宽 = Σ 列宽 + 列间隙。
  * DP 在给定序列上切 k 块，最小化「最大接缝割」，约束每段宽 ≤ 可用宽。

用法：
  python -I reconcile/geom10.py --k 9
  python -I reconcile/geom10.py --scan 8 12
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location(
    "a5", os.path.join(ROOT, "reconcile", "alloc_auth5.py"))
a5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a5)

MM = a5.MM
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")

W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
CONN_H = 390.5
CLEAR = 20.0
BAND = CONN_H + CLEAR
Y_LO = BAND
Y_HI = H_MIL - BAND
UH = Y_HI - Y_LO                    # 2417.3
EDGE = 30.0
GAP = 20.0
UW = W_MIL - 2 * EDGE               # 3877.0
MAX_DIP_PER_COL = int((UH + GAP) // (380.0 + GAP))    # 6


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def load_geom():
    return json.load(open(GEOM, encoding="utf-8"))


def dims(geom, fp):
    """真实 bbox (宽, 高)，rot=0 朝向。"""
    g = geom.get(fp)
    if not g:
        return 200.0, 100.0
    return g["w0"], g["h0"]


def pack(items, geom, uh, gap):
    """横放列装箱。items=[(w,h)]。返回 (总宽, 列数)。

    策略：按高降序 first-fit；列宽取列内最大宽。
    对同一高度组内按宽度降序，让宽件先占列，减少列宽浪费。
    """
    if not items:
        return 0.0, 0
    it = sorted(items, key=lambda z: (-z[1], -z[0]))
    cols = []
    for w, h in it:
        for c in cols:
            if c[0] + gap + h <= uh + 1e-9:
                c[0] += gap + h
                c[1] = max(c[1], w)
                break
        else:
            cols.append([h, w])
    if not cols:
        return float("inf"), 0
    return sum(c[1] for c in cols) + gap * (len(cols) - 1), len(cols)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int)
    ap.add_argument("--scan", nargs=2, type=int)
    ap.add_argument("--iter", type=int, default=20000)
    a = ap.parse_args()

    geom = load_geom()
    p = a5.load()
    n = p.n
    ics = p.ics
    icset = set(ics)

    out("")
    out("=" * 104)
    out("B04 真实几何重算   可用 %.0f x %.0f mil (%.1f x %.1f mm)   单列最多 %d 片 DIP"
        % (UW, UH, UW / MM, UH / MM, MAX_DIP_PER_COL))
    out("=" * 104)

    # ---------- 器件几何 ----------
    # 注意：order / members 里放的是**IC 序号**（0..n-1），不是 p.dev 的全局下标。
    # p.ics[c] 才是该序号对应的全局器件下标。
    dip_wh = {}
    for c, g in enumerate(ics):
        dip_wh[c] = dims(geom, p.dev[g]["fp"])

    # 每片 IC 归属的 LED 数（LED 必须和它所属 IC 同板）
    own = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_model.json"),
                         encoding="utf-8"))["owner"]
    ic2c = {g: i for i, g in enumerate(ics)}
    cell_of = {}
    for g, d in enumerate(p.dev):
        if d["kind"] == "IC":
            cell_of[g] = ic2c[g]
        elif d["kind"] != "CONN" and own[g] >= 0:
            cell_of[g] = ic2c[own[g]]

    # 每个 cell 的 LED 出货数
    cell_led = collections.Counter()
    cell_qr = collections.Counter()
    for g, d in enumerate(p.dev):
        c = cell_of.get(g)
        if c is None:
            continue
        if d["kind"] == "LED":
            cell_led[c] += 1
        elif d["kind"] in ("Q", "R"):
            cell_qr[c] += 1

    # ---------- 网表 ----------
    nets = [(nm, frozenset(cs)) for nm, (cs, hc) in p.hedge.items()]

    # ---------- 序列（低割） ----------
    adjw = [collections.Counter() for _ in range(n)]
    for _nm, cs in nets:
        lst = list(cs)
        if len(lst) < 2:
            continue
        w = 1.0 / (len(lst) ** 1.5)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adjw[lst[i]][lst[j]] += w
                adjw[lst[j]][lst[i]] += w
    deg = [sum(adjw[i].values()) for i in range(n)]

    def greedy(st):
        order, seen = [st], {st}
        while len(order) < n:
            cand = [c for c in range(n) if c not in seen]
            cand.sort(key=lambda c: (-sum(adjw[c][x] for x in seen), -deg[c]))
            order.append(cand[0])
            seen.add(cand[0])
        return order

    def prefix_cuts(order):
        pos = [0] * n
        for i, c in enumerate(order):
            pos[c] = i
        d = [0] * (n + 1)
        for _nm, cs in nets:
            if len(cs) < 2:
                continue
            lo = min(pos[c] for c in cs)
            hi = max(pos[c] for c in cs)
            if lo < hi:
                d[lo] += 1
                d[hi] -= 1
        cuts = [0] * (n + 1)
        cur = 0
        for i in range(n):
            cur += d[i]
            cuts[i + 1] = cur
        return cuts

    def soft(order):
        c = prefix_cuts(order)
        return sum(math.exp(x / 40.0) for x in c[1:-1])

    rnd = random.Random(20261128)
    best_o, best_c = None, None
    for s in range(min(n, 60)):
        o = greedy(s)
        c = soft(o)
        if best_c is None or c < best_c:
            best_o, best_c = o, c
    o = best_o[:]
    cur = best_c
    for _ in range(a.iter):
        if rnd.random() < 0.6:
            i = rnd.randrange(n)
            j = min(n - 1, max(0, i + rnd.randint(-6, 6)))
            if i == j:
                continue
            o2 = o[:]
            o2[i], o2[j] = o2[j], o2[i]
        else:
            i, j = rnd.randrange(n), rnd.randrange(n)
            if i == j:
                continue
            o2 = o[:]
            o2.insert(j, o2.pop(i))
        c2 = soft(o2)
        if c2 <= cur:
            o, cur = o2, c2
    order = o
    cuts = prefix_cuts(order)

    # ---------- 段宽（真实几何，缓存） ----------
    wcache = {}

    def wseg(i, j):
        key = (i, j)
        if key in wcache:
            return wcache[key]
        members = order[i:j]
        items = [dip_wh[m] for m in members]
        nl = sum(cell_led[c] for c in members)
        if nl:
            # LED 横放，单列可堆 (UH+GAP)//(120+GAP) = 17
            per = int((UH + GAP) // (120.0 + GAP))
            ncol = math.ceil(nl / per)
            # 把一整列 LED 当成一个 (290.2, 该列实际高) 的大块参与列装箱
            items = items + [(290.2, min(UH, per * 120.0 + (per - 1) * GAP))] * ncol
        w, _nc = pack(items, geom, UH, GAP)
        wcache[key] = w
        return w

    def board_stat(i, j):
        w = wseg(i, j)
        nled = sum(cell_led[c] for c in order[i:j])
        return w, len(order[i:j]), nled

    def solve(K):
        INF = 10 ** 9
        dp = [[(INF, INF)] * (n + 1) for _ in range(K + 1)]
        par = [[None] * (n + 1) for _ in range(K + 1)]
        dp[0][0] = (0, 0)
        for b in range(1, K + 1):
            for j in range(1, n + 1):
                for i in range(b - 1, j):
                    if dp[b - 1][i][0] >= INF:
                        continue
                    w = wseg(i, j)
                    if w > UW:
                        continue
                    seam = cuts[i] if i > 0 else 0
                    # 均衡：宽度低于 70% 罚分
                    frag = max(0.0, UW * 0.85 - w) / UW * 6000
                    m = max(dp[b - 1][i][0], seam)
                    s = dp[b - 1][i][1] + seam + int(frag)
                    if (m, s) < dp[b][j]:
                        dp[b][j] = (m, s)
                        par[b][j] = i
        if dp[K][n][0] >= INF:
            return None
        bounds = []
        j, b = n, K
        while b > 0:
            i = par[b][j]
            bounds.append((i, j))
            j, b = i, b - 1
        bounds.reverse()
        return bounds, dp[K][n][0]

    ks = [a.k] if a.k else list(range(a.scan[0], a.scan[1] + 1))
    out("")
    out("  %-3s %8s %9s %9s %s" % ("k", "最大接缝", "最宽板", "占宽%", "各板宽度%"))
    best = None
    for K in ks:
        r = solve(K)
        if not r:
            out("  %-3d %8s" % (K, "无解(宽度)"))
            continue
        bounds, mx = r
        ws = [wseg(i, j) for i, j in bounds]
        pcts = [100 * w / UW for w in ws]
        out("  %-3d %8d %9.0f %8.0f%%  %s"
            % (K, mx, max(ws), max(pcts),
               " ".join("%.0f" % x for x in pcts)))
        ok = mx <= 50 and max(ws) <= UW
        if ok and (best is None or K < best[0]):
            best = (K, bounds, mx, ws)
    if not best:
        out("")
        out("!! 所有 k 都不满足「接缝≤50 且 板宽≤100%」")
        return 1
    K, bounds, mx, ws = best
    out("")
    out("选定 k=%d   最大接缝 %d/50   最宽 %.0f mil = %.0f%%" % (K, mx, max(ws),
                                                          100 * max(ws) / UW))
    out("")
    out("-" * 104)
    out("每板明细（真实几何）")
    out("-" * 104)
    out("  %-3s %4s %4s %5s %5s %9s %7s %6s" % ("板", "IC", "LED", "Q/R", "列数",
                                              "宽 mil", "占宽%", "接缝"))
    rec = []
    for bi, (i, j) in enumerate(bounds):
        members = order[i:j]
        items = [dip_wh[m] for m in members]
        nl = sum(cell_led[c] for c in members)
        per = int((UH + GAP) // (120.0 + GAP))
        ncol_led = math.ceil(nl / per) if nl else 0
        items2 = items + [(290.2, min(UH, per * 120.0 + (per - 1) * GAP))] * ncol_led
        w, ncol = pack(items2, geom, UH, GAP)
        seam = cuts[j] if j < n else 0
        nqr = sum(cell_qr[c] for c in members)
        out("  %-3d %4d %4d %5d %5d %9.0f %6.0f%% %6d"
            % (bi + 1, len(members), nl, nqr, ncol, w, 100 * w / UW, seam))
        rec.append({"board": bi + 1, "n_ic": len(members), "n_led": nl,
                    "n_qr": nqr, "ncol": ncol, "width_mil": round(w, 1),
                    "width_pct": round(100 * w / UW, 1), "seam": seam,
                    "members": members})
    pth = os.path.join(ROOT, ".work", "auth", "B04_geom%d.json" % K)
    json.dump({"k": K, "uh": UH, "uw": UW, "band": BAND,
               "max_seam": mx, "order": order, "cuts": cuts,
               "boards": rec},
              open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
