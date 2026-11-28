#!/usr/bin/env python3
"""B04 组按真实 bbox 分配板数 —— 修正前两版的两个错误。

**错误 1（已修）**：IC 竖放。实测横放 6 片/列×4 列=24 片/板，竖放只有 2×9=18。
**错误 2（已修）**：可用高度用了 body_mm=7.4 推出 291 mil，真实连接器 bbox 是 390.5 mil。
  上下各留 410 → 可用高只剩 2407 mil（61.1mm），不是 2646。

真实容量（焊盘包络换成实测 bbox 后）：
  * 宽 3877 mil：4 列 797 宽 DIP（4×797+3×20=3250）
  * 高 2407 mil：每列 6 片 378 高 DIP（6×378+5×20=2370）
  * **纯 DIP 板 24 片；含 1 片 EPROM 的板 17 片；含 2 片 EPROM 的板 15 片**
    （EPROM 1468×685：占 2 列宽、列内只能堆 3 片）

161 片里 10 片是 EPROM。9 板若每板摊 1 片（17 片/板）总容量只有 153 < 161，装不下；
**必须把 EPROM 集中**：5 板各 2 片 EPROM（15 片）+ 4 板纯 DIP（24 片）= 171 ≥ 161。

接缝约束：单连接器 60 脚 - 10 电 = **50 信号脚/接缝**。

用法：
  python -I reconcile/geom12.py --k 9
  python -I reconcile/geom12.py --scan 9 14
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

W_MIL = 100.0 * MM                 # 3937.0
H_MIL = 82.0 * MM                  # 3228.3
CONN_H = 390.5                     # 实测 60P SMD 连接器 bbox 高度
CLEAR = 20.0
BAND = CONN_H + CLEAR              # 410.5
Y_LO = BAND
Y_HI = H_MIL - BAND
UH = Y_HI - Y_LO                   # 2407.2
EDGE = 30.0
GAP = 20.0
UW = W_MIL - 2 * EDGE              # 3877.0
SIG_PER_SEAM = 50   # 可被 --sig 覆盖


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def pack(items, uh=UH, gap=GAP):
    """横放列装箱。items=[(w,h)] -> (总宽, 列信息)。

    按高降序 first-fit；列宽取列内最大宽。
    """
    if not items:
        return 0.0, []
    it = sorted(items, key=lambda z: (-z[1], -z[0]))
    cols = []
    for w, h in it:
        for c in cols:
            if c[0] + gap + h <= uh + 1e-9:
                c[0] += gap + h
                c[1] = max(c[1], w)
                c[2].append((w, h))
                break
        else:
            cols.append([h, w, [(w, h)]])
    tw = sum(c[1] for c in cols) + gap * (len(cols) - 1)
    return tw, cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int)
    ap.add_argument("--scan", nargs=2, type=int)
    ap.add_argument("--iter", type=int, default=20000)
    ap.add_argument("--sig", type=int,
                    help="每接缝信号脚容量（默认 50 = 单连接器）")
    ap.add_argument("--cluster", action="store_true",
                    help="强制 EPROM 配对集中（实测会顶高接缝，仅诊断用）")
    args = ap.parse_args()

    global SIG_PER_SEAM
    if args.sig:
        SIG_PER_SEAM = args.sig
    geom = json.load(open(GEOM, encoding="utf-8"))
    p = a5.load()
    n = p.n
    ics = p.ics

    wh = {}
    for c, g in enumerate(ics):
        gg = geom[p.dev[g]["fp"]]
        wh[c] = (gg["w0"], gg["h0"])

    is_eprom = {}
    for c, g in enumerate(ics):
        is_eprom[c] = "PDIP-28" in p.dev[g]["fp"]
    n_ep = sum(1 for c in range(n) if is_eprom[c])

    # ---------- 随行件归属 ----------
    own = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_model.json"),
                         encoding="utf-8"))["owner"]
    ic2c = {g: i for i, g in enumerate(ics)}
    cell_of = {}
    for g, d in enumerate(p.dev):
        if d["kind"] == "IC":
            cell_of[g] = ic2c[g]
        elif d["kind"] != "CONN" and own[g] >= 0:
            cell_of[g] = ic2c[own[g]]
    for g, d in enumerate(p.dev):
        if d["kind"] != "CONN" and g not in cell_of:
            for c, gi in enumerate(ics):
                if p.dev[gi]["board"] == d["board"]:
                    cell_of[g] = c
                    break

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

    # ---------- 序列：低割（EPROM 作为强连接件自然会被摊开） ----------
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
    for _ in range(args.iter):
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

    # ---------- EPROM 对聚类 ----------
    # 10 片 EPROM 天然是 5 对，每对内部 16 个共享网（数据/地址总线）。
    # 每对必须同板：拆开会让接缝多背 16 个网，且两块板都要引这 16 根。
    # 做法：在这 5 对里选一对当"锚"，把其余 4 对整体挪到锚对后面，
    # 让 DP 能把它们连续切给不同板（每段 <= 3 片 EPROM，实际就是 2 片）。
    ep_ids = [c for c in range(n) if is_eprom[c]]
    # 用共享网数做对匹配
    eplinks = collections.Counter()
    for _nm, cs in nets:
        e = [x for x in cs if is_eprom[x]]
        for x in range(len(e)):
            for y in range(x + 1, len(e)):
                eplinks[(min(e[x], e[y]), max(e[x], e[y]))] += 1

    pairs = []
    used = set()
    # 贪心配对：每次取最強未配对边
    for (a, b), _w in eplinks.most_common():
        if a in used or b in used:
            continue
        pairs.append((a, b))
        used.add(a)
        used.add(b)
    singles = [c for c in ep_ids if c not in used]
    while len(singles) >= 2:
        pairs.append((singles.pop(0), singles.pop(0)))
    if singles:
        pairs.append((singles[0], None))
    out("  EPROM 配对: %d 对 %s"
        % (len(pairs), [("%s+%s" % (p.dev[p.ics[a]]["ref"],
                                    p.dev[p.ics[b]]["ref"] if b is not None else "-"))
                        for a, b in pairs]))

    # 重排：仅当 --cluster 时启用。实测强制集中会把接缝顶到 126
    # （EPROM 与外围 151 片之间有 155 个共享网，集中后全压在同一道接缝上）。
    pos = {c: i for i, c in enumerate(order)}
    pairs_sorted = sorted(pairs, key=lambda ab: min(pos[ab[0]],
                                                    pos[ab[1]] if ab[1] is not None else pos[ab[0]]))
    ep_seq = []
    for a, b in pairs_sorted:
        ep_seq.append(a)
        if b is not None:
            ep_seq.append(b)
    rest = [c for c in order if not is_eprom[c]]
    if args.cluster:
        order = ep_seq + rest
    cuts = prefix_cuts(order)

    # ---------- 段宽 ----------
    wcache = {}

    def wseg(i, j):
        key = (i, j)
        if key in wcache:
            return wcache[key]
        members = order[i:j]
        items = [wh[m] for m in members]
        nl = sum(cell_led[c] for c in members)
        if nl:
            per = int((UH + GAP) // (120.0 + GAP))       # LED 横放一列 17 片
            ncol = math.ceil(nl / per)
            lh = min(UH, per * 120.0 + (per - 1) * GAP)
            items = items + [(290.2, lh)] * ncol
        w, _cols = pack(items, UH, GAP)
        wcache[key] = w
        return w

    eprom_pre = [0] * (n + 1)
    for i, m in enumerate(order):
        eprom_pre[i + 1] = eprom_pre[i] + (1 if is_eprom[m] else 0)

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
                    # EPROM 约束：一段内超过 3 片会显著拉低容量，直接禁止
                    if eprom_pre[j] - eprom_pre[i] > 3:
                        continue
                    seam = cuts[i] if i > 0 else 0
                    frag = max(0.0, UW * 0.88 - w) / UW * 12000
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

    ks = [args.k] if args.k else list(range(args.scan[0], args.scan[1] + 1))
    out("")
    out("=" * 106)
    out("B04 真实几何分配   可用 %.0f x %.0f mil (%.1f x %.1f mm)   EPROM %d/161 片"
        % (UW, UH, UW / MM, UH / MM, n_ep))
    out("=" * 106)
    out("  容量：纯 DIP 板 24 片 / 含 1 EPROM 17 片 / 含 2 EPROM 15 片")
    out("")
    out("  %-3s %8s %8s %s" % ("k", "最大接缝", "最宽%", "各板宽度% + EPROM数"))
    best = None
    for K in ks:
        r = solve(K)
        if not r:
            out("  %-3d %8s" % (K, "无解(宽度)"))
            continue
        bounds, mx = r
        ws = [wseg(i, j) for i, j in bounds]
        eps = [sum(1 for m in order[i:j] if is_eprom[m]) for i, j in bounds]
        pcts = [100 * w / UW for w in ws]
        out("  %-3d %8d %7.0f%%  %s"
            % (K, mx, max(pcts),
               " ".join("%.0f(%d)" % (x, e) for x, e in zip(pcts, eps))))
        if mx <= SIG_PER_SEAM and max(ws) <= UW:
            if best is None or K < best[0]:
                best = (K, bounds, mx, ws, eps)
    if not best:
        out("")
        out("!! 所有 k 都不满足「接缝≤%d 且 板宽≤100%%」" % SIG_PER_SEAM)
        return 1
    K, bounds, mx, ws, eps = best
    out("")
    out("选定 k=%d   最大接缝 %d/%d   最宽 %.0f mil = %.0f%%"
        % (K, mx, SIG_PER_SEAM, max(ws), 100 * max(ws) / UW))
    out("")
    out("-" * 106)
    out("  %-3s %4s %4s %4s %5s %5s %9s %7s %5s" % (
        "板", "IC", "EP", "LED", "Q/R", "列数", "宽 mil", "占宽%", "接缝"))
    rec = []
    for bi, (i, j) in enumerate(bounds):
        members = order[i:j]
        items = [wh[m] for m in members]
        nl = sum(cell_led[c] for c in members)
        per = int((UH + GAP) // (120.0 + GAP))
        ncl = math.ceil(nl / per) if nl else 0
        if ncl:
            lh = min(UH, per * 120.0 + (per - 1) * GAP)
            items = items + [(290.2, lh)] * ncl
        w, cols = pack(items, UH, GAP)
        ne = sum(1 for m in members if is_eprom[m])
        nqr = sum(cell_qr[c] for c in members)
        seam = cuts[j] if j < n else 0
        out("  %-3d %4d %4d %4d %5d %5d %9.0f %6.0f%% %5d"
            % (bi + 1, len(members), ne, nl, nqr, len(cols), w,
               100 * w / UW, seam))
        rec.append({"board": bi + 1, "n_ic": len(members), "n_eprom": ne,
                    "n_led": nl, "n_qr": nqr, "ncol": len(cols),
                    "width_mil": round(w, 1), "width_pct": round(100 * w / UW, 1),
                    "seam": seam, "members": members})
    tot = collections.Counter()
    for r in rec:
        tot["ic"] += r["n_ic"]
        tot["led"] += r["n_led"]
        tot["qr"] += r["n_qr"]
    out("")
    out("  合计 IC %d  LED %d  Q/R %d" % (tot["ic"], tot["led"], tot["qr"]))
    pth = os.path.join(ROOT, ".work", "auth", "B04_geom%d.json" % K)
    json.dump({"k": K, "uh": UH, "uw": UW, "band": BAND, "conn_h": CONN_H,
               "max_seam": mx, "sig_per_seam": SIG_PER_SEAM,
               "order": order, "cuts": cuts, "boards": rec},
              open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
