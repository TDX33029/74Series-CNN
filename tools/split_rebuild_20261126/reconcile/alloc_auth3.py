#!/usr/bin/env python3
"""B04 组重分配 v3（权威网名 + 面积/引脚双硬约束）。

已用原板划分校验过的代价模型：
  板引脚需求 = |{ 信号网 n : n 触及该板的某单元 且 (n 跨板 或 n 是背板网) }|
  原 6 板划分实测 54/54/53/41/52/51，与连接器实际用脚 54/54/53/40/51/50 完全吻合。

目标（按优先级）：
  1. 任何板引脚需求 <= 54（硬）
  2. 任何板正面占用宽 <= 可用宽 3672 mil（硬）
  3. 板数尽量少
  4. 总引脚（= 需要接到连接器上的信号网数之和）尽量少 —— 直接决定飞线/背板复杂度

算法：
  * 超图多起点种子生长（连接强度 + 宽度均衡）
  * 超边感知 FM 精修，增益用真实 pin_need 增量 + 真实列装箱宽度增量
  * 对 k 从下界递增试，取第一个可行的 k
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
UW = 3937.0 - 2 * 25 - 215        # 3672
UH = 3228.35 - 2 * 25             # 3178.35
GAP = 30.0
LED_W, LED_H = 197.0, 79.0
LED_GAP = 20.0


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
    p.ic_area = [w * h for w, h in p.body]
    p.led = [0] * p.n
    p.back_area = [0.0] * p.n
    p.back_cnt = [0] * p.n
    for g, d in enumerate(dev):
        c = cell_of.get(g)
        if c is None:
            continue
        if d["kind"] == "LED":
            p.led[c] += 1
        elif d["kind"] in ("Q", "R"):
            w, h = body_mil(d["fp"])
            p.back_area[c] += w * h
            p.back_cnt[c] += 1

    hedge = {}
    bp = set()
    for nm, mem in nets.items():
        if nm in PWR:
            continue
        cs = set()
        hc = False
        for g, _pin in mem:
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

    out("IC 单元 %d   信号网 %d   背板网 %d" % (p.n, len(hedge), len(bp)))
    out("正面 IC 本体 %.1f in2  LED %.1f in2" %
        (sum(p.ic_area) / 1e6, sum(p.led) * LED_W * LED_H / 1e6))
    return p


def colpack(p, members, gap=GAP):
    """竖放列装箱。返回 (列数, IC 总宽, 最高列高)。"""
    by = collections.defaultdict(list)
    for i in members:
        w, h = p.body[i]
        cw, ch = (h, w) if h <= w else (w, h)
        by[(round(cw, 1), round(ch, 1))].append(i)
    ncol, tw, hmax = 0, 0.0, 0.0
    for (cw, ch), lst in sorted(by.items(), key=lambda z: -z[0][0]):
        per = max(1, int((UH + gap) // (ch + gap)))
        c = math.ceil(len(lst) / per)
        ncol += c
        tw += c * cw
        hmax = max(hmax, min(len(lst), per) * ch + (min(len(lst), per) - 1) * gap)
    tw += gap * (ncol - 1) if ncol > 1 else 0
    return ncol, tw, hmax


def width(p, members, gap=GAP):
    """正面总占用宽 = IC 列总宽 + LED 竖带 + 间隙。"""
    if not members:
        return 0.0
    _ncol, tw, _h = colpack(p, members, gap)
    nled = sum(p.led[i] for i in members)
    if nled:
        per_col = max(1, int((UH + LED_GAP) // (LED_H + LED_GAP)))
        led_cols = math.ceil(nled / per_col)
        band = led_cols * (LED_W + LED_GAP)
        return tw + gap + band
    return tw


def pin_need(p, owner, k):
    nb = collections.defaultdict(set)
    for nm, (cs, hc) in p.hedge.items():
        s = {owner[c] for c in cs}
        if len(s) > 1 or hc:
            for b in s:
                nb[b].add(nm)
    return [len(nb.get(b, ())) for b in range(k)]


def evaluate(p, owner, k):
    pn = pin_need(p, owner, k)
    by = collections.defaultdict(set)
    for c in range(p.n):
        by[owner[c]].add(c)
    wd = [width(p, sorted(by.get(b, ()))) for b in range(k)]
    return pn, wd, by


def cost(p, owner, k):
    pn, wd, by = evaluate(p, owner, k)
    pen = 0.0
    for b in range(k):
        if not by.get(b):
            pen += 1e6
            continue
        pen += max(0, pn[b] - CONN_SIG) * 1e5
        if wd[b] > UW:
            pen += (wd[b] / UW - 1.0) * 1e6
    return pen + sum(pn), pn, wd, by


def grow(p, k, rnd):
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
    load = [width(p, [s]) for s in seeds[:k]] + [0.0] * (k - len(seeds[:k]))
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
        load[b] = width(p, [i for i in range(n) if owner[i] == b])
    return owner


def refine(p, owner, k, rnd, iters):
    n = p.n
    cur = list(owner)
    base, pn, wd, by = cost(p, cur, k)
    for _ in range(iters):
        c = rnd.randrange(n)
        a = cur[c]
        if len(by[a]) <= 1:
            continue
        b = rnd.randrange(k)
        if b == a:
            continue
        cur[c] = b
        by[a].discard(c)
        by[b].add(c)
        sc, npn, nwd, nby = cost(p, cur, k)
        if sc <= base or rnd.random() < 0.0015:
            base, pn, wd, by = sc, npn, nwd, nby
        else:
            cur[c] = a
            by[b].discard(c)
            by[a].add(c)
    return cur


def solve(p, k, seeds, iters):
    best = None
    for s in range(seeds):
        rnd = random.Random(9001 + s * 211 + k * 37)
        o = grow(p, k, rnd)
        o = refine(p, o, k, rnd, iters)
        sc, pn, wd, by = cost(p, o, k)
        key = (max(0, max(pn) - CONN_SIG), max(0.0, max(wd) / UW - 1.0),
               sum(pn), max(pn))
        if best is None or key < best[0]:
            best = (key, list(o), pn, wd, by)
    return best


def main():
    p = load()
    ks = [int(x) for x in (sys.argv[1:] or list(range(9, 17)))]
    res = {}
    for k in ks:
        key, o, pn, wd, by = solve(p, k, 6, 6000)
        res[k] = (key, o, pn, wd, by)
        ok = max(pn) <= CONN_SIG and max(wd) <= UW
        out("k=%2d  %s  最大引脚 %3d/54  总引脚 %4d  最大占宽 %5.0f%%   明细 %s"
            % (k, "可行" if ok else "不可", max(pn), sum(pn),
               100 * max(wd) / UW,
               " ".join("%d|%d%%" % (a, round(100 * b / UW)) for a, b in zip(pn, wd))))
        sys.stdout.flush()

    pick = None
    for k in sorted(res):
        key, o, pn, wd, by = res[k]
        if max(pn) <= CONN_SIG and max(wd) <= UW:
            pick = k
            break
    if pick is None:
        pick = min(res, key=lambda k: res[k][0])
        out("!! 无可行 k，取最优 k=%d" % pick)

    key, owner, pn, wd, by = res[pick]
    out("")
    out("=" * 92)
    out("选定 B04 -> %d 张板   最大引脚 %d/54   总引脚 %d   最大占宽 %.0f%%"
        % (pick, max(pn), sum(pn), 100 * max(wd) / UW))
    out("=" * 92)

    dev, ics = p.dev, p.ics
    # 器件 -> 板
    ic2c = {g: i for i, g in enumerate(ics)}
    dev_board = {}
    for g, d in enumerate(dev):
        if d["kind"] == "IC":
            dev_board[g] = owner[ic2c[g]]
        else:
            M2 = json.load(open(MODEL, encoding="utf-8"))
    own2 = json.load(open(MODEL, encoding="utf-8"))["owner"]
    for g, d in enumerate(dev):
        if d["kind"] != "IC" and own2[g] >= 0:
            dev_board[g] = owner[ic2c[own2[g]]]

    outrec = {"group": "B04", "parts": pick, "max_pin": max(pn),
              "total_pin": sum(pn), "boards": []}
    for b in range(pick):
        mem = sorted(by.get(b, []))
        srcs = collections.Counter(dev[ics[c]]["board"] for c in mem)
        npin = collections.Counter(dev[ics[c]]["npin"] for c in mem)
        nq = sum(1 for g, d in enumerate(dev) if d["kind"] == "Q" and dev_board.get(g) == b)
        nr = sum(1 for g, d in enumerate(dev) if d["kind"] == "R" and dev_board.get(g) == b)
        nled = sum(1 for g, d in enumerate(dev) if d["kind"] == "LED" and dev_board.get(g) == b)
        back = sum(p.back_area[c] for c in mem)
        out("")
        out("板%-2d IC %2d  LED %2d  Q %2d  R %2d   引脚 %2d/54  占宽 %.0f/%.0f  背面 %.2f in2"
            % (b + 1, len(mem), nled, nq, nr, pn[b], wd[b], UW, back / 1e6))
        out("     DIP: %s" % " ".join("%d脚x%d" % (a, c) for a, c in sorted(npin.items())))
        out("     来源: %s" % " ".join("%s x%d" % (a, c) for a, c in sorted(srcs.items())))
        outrec["boards"].append({
            "board": b + 1, "n_ic": len(mem), "n_led": nled, "n_q": nq, "n_r": nr,
            "ic_idx": mem,
            "ic_uid": [dev[ics[c]]["uid"] for c in mem],
            "ic_ref": [dev[ics[c]]["ref"] for c in mem],
            "ic_src": [dev[ics[c]]["board"] for c in mem],
            "ic_fp": [dev[ics[c]]["fp"] for c in mem],
            "pin_need": pn[b], "width_mil": round(wd[b], 1),
            "back_in2": round(back / 1e6, 3),
            "src_mix": dict(srcs),
        })

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(outrec, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
