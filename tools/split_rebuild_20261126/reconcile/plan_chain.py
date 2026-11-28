#!/usr/bin/env python3
"""B04 组重组（链式 2×30 SMD 方案）最终规划。

参考器件（用户在 Board1/P1 放置）：
  YXY-PZ2.54-2X30PIN-SMT
  封装 HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4
  S7.4 => 本体宽 7.4mm；2 排 × 30 脚，pitch 2.54mm，总长 30×2.54 = 76.2mm

拓扑：
  每板上下各一组「排针+排母」（各 60 脚）=> 单板对外 120 脚
  板与板首尾相扣成链；链尾保留原始 2×32 通孔连接器做模块间互联

两个约束的角色变化（这是本次重组的全部要点）：
  * 引脚：原来每板 54 信号脚是死结（原 6 板 3 张顶满）。
          现在每个连接器 50 信号脚、每板两个 => 板内网不再占脚，只有跨板网占。
  * 面积：连接器吃掉板上下边缘 => 可用高度减少，成为新的唯一瓶颈。

因此**可以全局重排**（不再需要为了引脚而把功能模块绑在一条板上），
板数由面积决定，跨板网由链序优化吸收。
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
UW = a5.UW                       # 3672 mil
UH = a5.UH                       # 3178.35 mil
BOARD_W_MM, BOARD_H_MM = 100.0, 82.0
PWR = a5.PWR

CONN_PINS = 60
CONN_BODY_MM = 7.4               # S7.4
CONN_LEN_MM = 30 * 2.54          # 76.2
PWR_PINS = 10                    # 每连接器 GND4 + +5V4 + +VLED2
SIG_PER_CONN = CONN_PINS - PWR_PINS


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def colpack_uh(p, members, uh, gap=30.0):
    """列装箱，可用列高 = uh。"""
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


def width_uh(p, members, uh):
    if not members:
        return 0.0
    _n, tw = colpack_uh(p, members, uh)
    nled = sum(p.led[i] for i in members)
    if nled:
        per = max(1, int((uh + 20.0) // (79.0 + 20.0)))
        cols = math.ceil(nled / per)
        return tw + 30.0 + cols * (197.0 + 20.0)
    return tw


def gh_partition(p, k, uh, rnd, iters=9000):
    """超图分区：最小化跨板网，宽度均衡。"""
    n = p.n
    adj = [collections.Counter() for _ in range(n)]
    for nm, (cs, hc) in p.hedge.items():
        lst = list(cs)
        if len(lst) < 2:
            continue
        wgt = 1.0 / (len(lst) - 1) * (2.0 if hc else 1.0)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adj[lst[i]][lst[j]] += wgt
                adj[lst[j]][lst[i]] += wgt
    deg = [sum(adj[i].values()) for i in range(n)]
    order = sorted(range(n), key=lambda i: -deg[i])
    owner = [-1] * n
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
    for i, s in enumerate(seeds[:k]):
        owner[s] = i
    load = [width_uh(p, {s}, uh) for s in seeds[:k]]
    left = [i for i in range(n) if owner[i] < 0]
    while left:
        b = min(range(k), key=lambda x: load[x])
        best, bs = None, None
        for c in left:
            s = sum(adj[c][j] for j in range(n) if owner[j] == b)
            sc = (-s, -deg[c])
            if bs is None or sc < bs:
                bs, best = sc, c
        owner[best] = b
        left = [x for x in left if x != best]
        load[b] = width_uh(p, {i for i in range(n) if owner[i] == b}, uh)

    # 精修
    cur = list(owner)
    by = collections.defaultdict(set)
    for c in range(n):
        by[cur[c]].add(c)
    netb = {nm: {cur[c] for c in cs} for nm, (cs, hc) in p.hedge.items()}

    def sc_of():
        cuts = sum(1 for nm, s in netb.items() if len(s) > 1)
        wd = [width_uh(p, by[b], uh) for b in range(k)]
        pen = sum(max(0.0, w / (UW * 0.95) - 1.0) for w in wd) * 1e5
        pen += sum(1 for w in wd if w == 0) * 1e6
        return pen + cuts, cuts, wd

    best_sc, cuts, wd = sc_of()
    for _ in range(iters):
        c = rnd.randrange(n)
        a, b = cur[c], rnd.randrange(k)
        if a == b or len(by[a]) <= 1:
            continue
        cur[c] = b
        by[a].discard(c)
        by[b].add(c)
        for nm in p.cell_h[c]:
            netb[nm] = {cur[x] for x in p.hedge[nm][0]}
        s2, cu2, wd2 = sc_of()
        if s2 <= best_sc or rnd.random() < 0.0008:
            best_sc, cuts, wd = s2, cu2, wd2
        else:
            cur[c] = a
            by[b].discard(c)
            by[a].add(c)
            for nm in p.cell_h[c]:
                netb[nm] = {cur[x] for x in p.hedge[nm][0]}
    return cur, by, cuts, wd


def best_chain(p, owner, k, rnd):
    """找链序使最大接缝最小。k<=9 全排列，否则贪心+2opt。"""
    # 板间共享网数矩阵
    netb = collections.defaultdict(set)
    for nm, (cs, hc) in p.hedge.items():
        netb[nm] = {owner[c] for c in cs}
    sh = [[0] * k for _ in range(k)]
    for nm, s in netb.items():
        if len(s) < 2:
            continue
        for a in s:
            for b in s:
                if a != b:
                    sh[a][b] += 1

    def seams_perms(order):
        cuts = []
        for i in range(len(order) - 1):
            seen = set(order[:i + 1])
            c = 0
            for nm, s in netb.items():
                if len(s) > 1 and (s & seen) and (s - seen):
                    c += 1
            cuts.append(c)
        return cuts

    best = None
    if k <= 9:
        for perm in itertools.permutations(range(k)):
            cuts = seams_perms(perm)
            key = (max(cuts), sum(cuts))
            if best is None or key < best[0]:
                best = (key, perm, cuts)
        return best[1], best[2]

    # 贪心
    start = max(range(k), key=lambda x: sum(sh[x]))
    order = [start]
    while len(order) < k:
        cur = order[-1]
        nxt = max((x for x in range(k) if x not in order),
                  key=lambda x: sh[cur][x])
        order.append(nxt)
    improved = True
    best_cuts = seams_perms(order)
    best_key = (max(best_cuts), sum(best_cuts))
    while improved:
        improved = False
        for i in range(k):
            for j in range(i + 1, k):
                o2 = order[:]
                o2[i], o2[j] = o2[j], o2[i]
                c2 = seams_perms(o2)
                k2 = (max(c2), sum(c2))
                if k2 < best_key:
                    order, best_key, best_cuts = o2, k2, c2
                    improved = True
    return order, best_cuts


def main():
    p = a5.load()
    rnd = random.Random(20261128)

    out("")
    out("=" * 104)
    out("一、参考器件")
    out("=" * 104)
    out("  器件        YXY-PZ2.54-2X30PIN-SMT")
    out("  封装        HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4")
    out("  规格        2 排 × 30 脚，pitch 2.54mm，本体宽 7.4mm，总长 %.1fmm" % CONN_LEN_MM)
    out("  每板用量    上下各一组（排针+排母）=> 对外 %d 脚" % (2 * CONN_PINS))
    out("  电源脚      %d/连接器（GND×4 + +5V×4 + +VLED×2）=> 信号 %d/连接器"
        % (PWR_PINS, SIG_PER_CONN))

    out("")
    out("=" * 104)
    out("二、连接器的面积代价（敏感度）")
    out("=" * 104)
    out("  %-10s %10s %12s %10s" % ("占高/个", "IC可用高", "可用高(mil)", "宽度放大"))
    BANDS = [7.4, 8.0, 9.0, 10.0]
    for bm in BANDS:
        uh = (BOARD_H_MM - 2 * bm) * MM
        out("  %7.1f mm %8.1f mm %12.0f %9.2f x" % (bm, BOARD_H_MM - 2 * bm, uh, UH / uh))
    BAND = 8.0
    UH_NEW = (BOARD_H_MM - 2 * BAND) * MM
    out("  -> 采用 %.1fmm/个：IC 可用高 %.0f mil（原 %.0f，-%.0f%%）"
        % (BAND, UH_NEW, UH, 100 * (1 - UH_NEW / UH)))

    out("")
    out("=" * 104)
    out("三、板数扫描（全局重排，链序优化）")
    out("=" * 104)
    out("  %-3s %-32s %6s %6s %8s %8s %s"
        % ("k", "各板宽度占用", "总跨网", "最大割", "容量", "穿板", "判定"))
    rows = []
    for k in (6, 7, 8, 9, 10):
        best = None
        for s in range(4):
            r2 = random.Random(1200 + s * 97 + k * 31)
            owner, by, cuts, wd = gh_partition(p, k, UH_NEW, r2, iters=6000)
            order, seams = best_chain(p, owner, k, r2)
            key = (max(0, max(wd) / UW - 1.0) * 1e6 + max(0, max(seams) - SIG_PER_CONN) * 1e5
                   + max(seams) * 100 + sum(seams))
            if best is None or key < best[0]:
                best = (key, owner, by, cuts, wd, order, seams)
        key, owner, by, cuts, wd, order, seams = best
        # 穿板流量
        netb = collections.defaultdict(set)
        for nm, (cs, hc) in p.hedge.items():
            netb[nm] = {owner[c] for c in cs}
        pos = {b: i for i, b in enumerate(order)}
        through = [0] * k
        for nm, s in netb.items():
            if len(s) < 2:
                continue
            ps = sorted(pos[b] for b in s)
            for q in range(ps[0] + 1, ps[-1]):
                through[q] += 1
        okw = all(w <= UW for w in wd)
        oks = max(seams) <= SIG_PER_CONN
        verdict = ("可行" if (okw and oks) else
                   ("宽超" if not okw else "脚超"))
        out("  %-3d %-32s %6d %6d %8s %8d %s"
            % (k, " ".join("%.0f%%" % (100 * w / UW) for w in wd),
               cuts, max(seams), "%d" % SIG_PER_CONN, max(through), verdict))
        rows.append({"k": k, "widths": [round(100 * w / UW, 1) for w in wd],
                     "cuts": cuts, "max_seam": max(seams), "seams": seams,
                     "max_through": max(through),
                     "ok": okw and oks, "order": order})
        sys.stdout.flush()

    # 选最小可行 k
    pick = None
    for r in rows:
        if r["ok"]:
            pick = r
            break
    out("")
    if pick:
        out("  ** 最小可行板数 = %d 张 **" % pick["k"])
    else:
        out("  !! 6-10 张范围内无可行解")

    if pick:
        k = pick["k"]
        # 重跑一次拿到完整明细
        best = None
        for s in range(4):
            r2 = random.Random(1200 + s * 97 + k * 31)
            owner, by, cuts, wd = gh_partition(p, k, UH_NEW, r2, iters=6000)
            order, seams = best_chain(p, owner, k, r2)
            if best is None or (max(seams), sum(seams)) < best[0]:
                best = ((max(seams), sum(seams)), owner, by, cuts, wd, order, seams)
        _kk, owner, by, cuts, wd, order, seams = best
        out("")
        out("=" * 104)
        out("四、最终方案：%d 张板，链序如下" % k)
        out("=" * 104)
        out("  %-3s %6s %6s %8s %8s %8s  %s"
            % ("位", "IC", "LED", "宽%", "上割", "下割", "器件构成"))
        for i, b in enumerate(order):
            mem = sorted(by[b])
            up = seams[i - 1] if i > 0 else 0
            dn = seams[i] if i < len(seams) else 0
            types = collections.Counter(p.dev[p.ics[c]]["fp"].split("_")[0] for c in mem)
            out("  %-3d %6d %6d %7.0f%% %8d %8d  %s"
                % (i + 1, len(mem), sum(p.led[c] for c in mem),
                   100 * wd[b] / UW, up, dn,
                   " ".join("%s×%d" % (t, n) for t, n in sorted(types.items()))))
        out("")
        out("  最大接缝 %d / %d 信号脚（余量 %d）" % (max(seams), SIG_PER_CONN,
                                                    SIG_PER_CONN - max(seams)))
        out("  最大宽度 %.0f%%（可用 %.0f mil，实占 %.0f mil）"
            % (100 * max(wd) / UW, UW, max(wd)))
        # 电源过链电流提示
        out("")
        out("  链尾（第 %d 位）保留原始 2×32 通孔连接器做模块间互联" % k)

        rec = {"scheme": "chain-2x30-smd", "connector": {
            "device": "YXY-PZ2.54-2X30PIN-SMT",
            "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
            "pins": CONN_PINS, "body_mm": CONN_BODY_MM, "length_mm": CONN_LEN_MM},
            "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
            "pwr_pins": PWR_PINS, "sig_per_conn": SIG_PER_CONN,
            "parts": k, "max_seam": max(seams), "seams": seams,
            "chain": []}
        pos = {b: i for i, b in enumerate(order)}
        for i, b in enumerate(order):
            mem = sorted(by[b])
            rec["chain"].append({
                "pos": i + 1, "n_ic": len(mem),
                "ic_idx": mem,
                "ic_ref": [p.dev[p.ics[c]]["ref"] for c in mem],
                "ic_uid": [p.dev[p.ics[c]]["uid"] for c in mem],
                "ic_fp": [p.dev[p.ics[c]]["fp"] for c in mem],
                "ic_src": [p.dev[p.ics[c]]["board"] for c in mem],
                "n_led": sum(p.led[c] for c in mem),
                "n_q": sum(p.nq[c] for c in mem),
                "n_r": sum(p.nr[c] for c in mem),
                "width_mil": round(wd[b], 1),
                "width_pct": round(100 * wd[b] / UW, 1),
            })
        pth = os.path.join(ROOT, ".work", "auth", "B04_chain_final.json")
        json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("")
        out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
