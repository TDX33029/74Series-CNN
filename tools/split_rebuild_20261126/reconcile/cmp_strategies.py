#!/usr/bin/env python3
"""对比两种 B04 重组策略的真实代价（用权威网名）。

策略 A（层次式）：尊重原板功能缝，把若干原板各切一刀。
策略 B（全局池化）：161 片 IC 完全自由，任意混合。

度量：总引脚 = Σ_板 |{ 信号网 n : n 触及该板 且 (n 跨板 或 n 是背板网) }|
      （已用原板划分校验：54/54/53/41/52/51，与连接器实际用脚吻合）

结论用于选路：谁的总引脚少、最大引脚 <= 54。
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
MM = 39.3700787
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
CONN_SIG = 54
UW = 3937.0 - 2 * 25 - 215
UH = 3228.35 - 2 * 25
GAP = 30.0
LED_W, LED_H, LED_GAP = 197.0, 79.0, 20.0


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
    p.body = [body_mil(dev[gi]["fp"]) for gi in p.ics]
    p.led = [0] * p.n
    for g, d in enumerate(dev):
        c = cell_of.get(g)
        if c is not None and d["kind"] == "LED":
            p.led[c] += 1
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
    """真实列装箱（竖放）：每列高度上限 UH，同列可混装不同长度。

    返回 (列数, 总宽, 最高列高)。
    """
    items = []
    for i in members:
        w, h = p.body[i]
        cw, ch = (h, w) if h <= w else (w, h)     # 竖放：宽=短边，高=长边
        items.append((ch, cw, i))
    items.sort(key=lambda z: -z[0])
    cols = []                                     # [used_h, max_cw]
    for ch, cw, _i in items:
        placed = False
        for c in cols:
            if c[0] + gap + ch <= UH + 1e-9:
                c[0] += gap + ch
                c[1] = max(c[1], cw)
                placed = True
                break
        if not placed:
            cols.append([ch, cw])
    if not cols:
        return 0, 0.0, 0.0
    tw = sum(c[1] for c in cols) + gap * (len(cols) - 1)
    return len(cols), tw, max(c[0] for c in cols)


def width(p, members, gap=GAP):
    if not members:
        return 0.0
    _n, tw, _h = colpack(p, sorted(members), gap)
    nled = sum(p.led[i] for i in members)
    if nled:
        per = max(1, int((UH + LED_GAP) // (LED_H + LED_GAP)))
        cols = math.ceil(nled / per)
        return tw + gap + cols * (LED_W + LED_GAP)
    return tw


def boards_of_nets(p, owner):
    """net -> 板集合"""
    return {nm: {owner[c] for c in cs} for nm, (cs, hc) in p.hedge.items()}


def pin_need(p, owner, k):
    nb = collections.defaultdict(set)
    for nm, (cs, hc) in p.hedge.items():
        s = {owner[c] for c in cs}
        if len(s) > 1 or hc:
            for b in s:
                nb[b].add(nm)
    return [len(nb.get(b, ())) for b in range(k)]


# ---------------- 策略 A：层次式（原板内切分） ----------------
def hier_split(p, k, rnd, iters=4000):
    """以原板为单位，把每张原板切成 1..3 份，总份数 = k。"""
    byb = collections.defaultdict(list)
    for c in range(p.n):
        byb[p.src[c]].append(c)
    boards = sorted(byb)
    owner = [-1] * p.n
    # 初始：每原板 1 份
    groups = []          # [(原板, [cells...])]
    for b in boards:
        groups.append((b, byb[b]))
    # 反复切"最宽"的那组，直到 k 组
    while len(groups) < k:
        # 选宽度最大且成员>3 的组
        cand = [i for i, (_b, m) in enumerate(groups) if len(m) >= 4]
        if not cand:
            break
        i = max(cand, key=lambda j: width(p, groups[j][1]))
        b, mem = groups[i]
        half = len(mem) // 2
        # 顺序按行坐标（同原板内尽量按信号流切）
        srt = sorted(mem, key=lambda c: (p.body[c][1], p.body[c][0]))
        g1, g2 = srt[:half], srt[half:]
        groups[i] = (b, g1)
        groups.append((b, g2))
    kk = len(groups)
    for gi, (_b, mem) in enumerate(groups):
        for c in mem:
            owner[c] = gi
    # 精修：只在组间搬动，用真实 pin 代价
    return owner, kk


# ---------------- 策略 B：全局池化 ----------------
def pool_part(p, k, rnd, iters=4000):
    n = p.n
    adj = [collections.Counter() for _ in range(n)]
    for nm, (cs, hc) in p.hedge.items():
        lst = list(cs)
        if len(lst) < 2:
            continue
        wgt = 1.0 / (len(lst) - 1) * (2.5 if hc else 1.0)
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
    load = [width(p, {s}) for s in seeds[:k]]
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
        load[b] = width(p, {i for i in range(n) if owner[i] == b})
    return owner


def polish(p, owner, k, rnd, iters):
    """通用单点移动精修，代价 = 硬惩罚 + 总引脚。"""
    n = p.n
    cur = list(owner)

    def sc_of(o):
        pn = pin_need(p, o, k)
        by = collections.defaultdict(set)
        for c in range(n):
            by[o[c]].add(c)
        wd = [width(p, by.get(b, set())) for b in range(k)]
        pen = 0.0
        for b in range(k):
            if not by.get(b):
                pen += 1e6
                continue
            pen += max(0, pn[b] - CONN_SIG) * 1e5
            pen += max(0.0, wd[b] / UW - 1.0) * 1e6
        return pen + sum(pn), pn, wd

    base, pn, wd = sc_of(cur)
    for _ in range(iters):
        c = rnd.randrange(n)
        a = cur[c]
        b = rnd.randrange(k)
        if a == b:
            continue
        if sum(1 for x in cur if x == a) <= 1:
            continue
        cur[c] = b
        s2, pn2, wd2 = sc_of(cur)
        if s2 <= base or rnd.random() < 0.001:
            base, pn, wd = s2, pn2, wd2
        else:
            cur[c] = a
    return cur, pn, wd


def main():
    p = load()
    out("IC %d  信号网 %d  背板网 %d" % (p.n, len(p.hedge), len(p.bp)))

    # 基准：原板划分
    srcs = sorted(set(p.src))
    base_owner = [srcs.index(s) for s in p.src]
    bpn = pin_need(p, base_owner, len(srcs))
    bwd = [width(p, {c for c in range(p.n) if base_owner[c] == b}) for b in range(len(srcs))]
    out("")
    out("基准 = 原 6 板划分：引脚 %s  总 %d  占宽 %s"
        % (bpn, sum(bpn), [round(100 * w / UW) for w in bwd]))

    for k in (9, 10, 11, 12):
        out("")
        out("---- k=%d ----" % k)
        # A 层次
        bestA = None
        for s in range(5):
            rnd = random.Random(555 + s * 91 + k)
            o, kk = hier_split(p, k, rnd)
            o, pn, wd = polish(p, o, kk, rnd, 3000)
            key = (max(0, max(pn) - CONN_SIG), max(0.0, max(wd) / UW - 1.0), sum(pn))
            if bestA is None or key < bestA[0]:
                bestA = (key, o, pn, wd, kk)
        _k, o, pn, wd, kk = bestA
        out("A 层次式  %d 板  最大引脚 %3d  总引脚 %4d  最大占宽 %3d%%  %s"
            % (kk, max(pn), sum(pn), round(100 * max(wd) / UW),
               "可行" if max(pn) <= CONN_SIG and max(wd) <= UW else "不可"))

        # B 池化
        bestB = None
        for s in range(5):
            rnd = random.Random(777 + s * 113 + k)
            o = pool_part(p, k, rnd)
            o, pn, wd = polish(p, o, k, rnd, 3000)
            key = (max(0, max(pn) - CONN_SIG), max(0.0, max(wd) / UW - 1.0), sum(pn))
            if bestB is None or key < bestB[0]:
                bestB = (key, o, pn, wd, k)
        _k, o, pn, wd, kk = bestB
        out("B 全局池  %d 板  最大引脚 %3d  总引脚 %4d  最大占宽 %3d%%  %s"
            % (kk, max(pn), sum(pn), round(100 * max(wd) / UW),
               "可行" if max(pn) <= CONN_SIG and max(wd) <= UW else "不可"))
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
