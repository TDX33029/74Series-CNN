#!/usr/bin/env python3
"""B04 组重分配 v2：超图 k 路分区，目标 = 连接器引脚需求最小。

为什么目标不是"跨板网络数"而是"引脚需求"：
  每张板只有 64 脚连接器，4×GND + 4×+5V + 2×+VLED 占 10 脚，剩 54 个信号脚。
  一条网若被切到 m 张板，每张板都要为它占 1 个脚 —— 真实代价是 m 个脚，
  不是 1 个"跨网"。所以目标函数必须是

      pin_need[b] = |{ n : b ∈ boards(n) 且 (|boards(n)|>=2 或 n 是背板网) }|
      约束        pin_need[b] <= 54

算法：
  * 超图（每条信号网是一个超边，节点是 IC 单元）
  * 多起点种子生长 + 超边感知的 k 路 FM 精修（增益按"整条超边离开/进入"计）
  * 面积按真实列装箱（竖放，列宽=本体短边，通道 30mil）+ 正面右侧 LED 竖带
  * 硬惩罚：pin_need>54、占宽>可用宽、空板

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
LED_BAND_W = 260.0
GAP = 30.0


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
        return 197.0, 79.0
    return 200.0, 100.0


class P:
    pass


def load():
    M = json.load(open(MODEL, encoding="utf-8"))
    dev, own, dp, nets = M["devices"], M["owner"], M["dev_pins"], M["nets"]
    p = P()
    p.dev = dev
    p.ics = [g for g, d in enumerate(dev) if d["kind"] == "IC"]
    p.n = len(p.ics)
    ic2c = {g: i for i, g in enumerate(p.ics)}

    free = [g for g, d in enumerate(dev) if own[g] < 0 and d["kind"] in ("R", "Q", "LED")]
    for g in free:
        b = dev[g]["board"]
        for c, gi in enumerate(p.ics):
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
    p.led_cnt = [0] * p.n
    p.back_area = [0.0] * p.n
    for g, d in enumerate(dev):
        c = cell_of.get(g)
        if c is None:
            continue
        if d["kind"] == "LED":
            p.led_cnt[c] += 1
        elif d["kind"] in ("Q", "R"):
            w, h = body_mil(d["fp"])
            p.back_area[c] += w * h

    # 超边
    backplane = set()
    hedges = {}          # net -> frozenset(cells)
    for n, mem in nets.items():
        if n in PWR:
            continue
        cs = set()
        for g, _pin in mem:
            if dev[g]["kind"] == "CONN":
                backplane.add(n)
                continue
            c = cell_of.get(g)
            if c is not None:
                cs.add(c)
        if len(cs) >= 2:
            hedges[n] = frozenset(cs)
        elif len(cs) == 1 and n in backplane:
            hedges[n] = frozenset(cs)      # 单成员背板网：仍要占 1 脚
    p.hedges = hedges
    p.backplane = backplane
    p.cell_hedges = [[] for _ in range(p.n)]
    for n, cs in hedges.items():
        for c in cs:
            p.cell_hedges[c].append(n)

    out("IC 单元 %d   超边（信号网）%d   其中背板网 %d"
        % (p.n, len(hedges), len(backplane & set(hedges))))
    out("正面 IC 本体 %.1f in2 + LED %.1f in2   背面 %.1f in2"
        % (sum(w * h for w, h in p.body) / 1e6,
           sum(w * h for i in range(p.n) for w, h in [body_mil("LED-TH")]) * 0 / 1e6
           + sum(p.led_cnt) * 197.0 * 79.0 / 1e6,
           sum(p.back_area) / 1e6))
    return p


def colpack(p, members, gap):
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


def width_of(p, members, gap=GAP):
    ncol, tw, _h = colpack(p, members, gap)
    led = sum(p.led_cnt[i] for i in members)
    # LED 竖带：每个 LED 79 mil 高 + 20 间隙，按列高限制分行
    led_cols = max(1, math.ceil(led * (79.0 + 20.0) / (UH + 20.0))) if led else 0
    band = led_cols * (197.0 * 0 + 79.0) if led else 0.0
    band = led_cols * 90.0 if led else 0.0
    return tw + (band + gap if led else 0.0), ncol


def pin_need(p, owner, k):
    boards_of = collections.defaultdict(set)
    for c, b in enumerate(owner):
        boards_of[c] = {b}
    nb = collections.defaultdict(set)
    for n, cs in p.hedges.items():
        s = {owner[c] for c in cs}
        if len(s) > 1 or n in p.backplane:
            for b in s:
                nb[b].add(n)
    return [len(nb.get(b, ())) for b in range(k)]


def stats(p, owner, k, gap=GAP):
    pn = pin_need(p, owner, k)
    by = collections.defaultdict(list)
    for c in range(p.n):
        by[owner[c]].append(c)
    widths = []
    fits = []
    for b in range(k):
        mem = by.get(b, [])
        if not mem:
            widths.append(0.0)
            fits.append(False)
            continue
        w, _ = width_of(p, mem, gap)
        widths.append(w)
        fits.append(w <= UW + 1e-9)
    return pn, widths, fits, by


def score(p, owner, k, gap=GAP):
    pn, widths, fits, by = stats(p, owner, k, gap)
    pen = 0.0
    for b in range(k):
        if not by.get(b):
            pen += 50000
            continue
        pen += max(0, pn[b] - CONN_SIG) * 3000
        if widths[b] > UW:
            pen += (widths[b] / UW - 1.0) * 30000
    bal = (max(widths) - min(w for w in widths if w > 0)) * 1.0 if any(widths) else 0
    return pen + sum(pn) * 1.0 + bal, pn, widths, fits, by


def seed_grow(p, k, rnd):
    """种子生长：按超边连接强度，兼顾宽度均衡。"""
    n = p.n
    # 单元-单元权重（超边 1/(m-1) 归一，减少大网的支配）
    adj = [collections.Counter() for _ in range(n)]
    for nm, cs in p.hedges.items():
        lst = list(cs)
        if len(lst) < 2:
            continue
        wgt = 1.0 / (len(lst) - 1)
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
    load = [0.0] * k
    for i in range(k):
        load[i] = width_of(p, [seeds[i]])[0] if i < len(seeds) else 0.0

    left = [i for i in range(n) if owner[i] < 0]
    while left:
        # 最空的分区先挑
        b = min(range(k), key=lambda x: load[x])
        best, bs = None, None
        for c in left:
            s = sum(adj[c][j] for j in range(n) if owner[j] == b)
            sc = (-s, -deg[c])
            if bs is None or sc < bs:
                bs, best = sc, c
        owner[best] = b
        load[b] = width_of(p, [i for i in range(n) if owner[i] == b])[0]
        left.remove(best)
    return owner


def fm_pass(p, owner, k, rnd):
    """超边感知单点移动：算 pin_need 与宽度的真实增量。"""
    n = p.n
    cur = list(owner)
    by = collections.defaultdict(set)
    for c in range(n):
        by[cur[c]].add(c)
    # 每条超边的当前板集合
    bset = {}
    for nm, cs in p.hedges.items():
        bset[nm] = {cur[c] for c in cs if c in cs}
    # 每板的引脚网集合
    pin = [set() for _ in range(k)]
    for nm, s in bset.items():
        if len(s) > 1 or nm in p.backplane:
            for b in s:
                pin[b].add(nm)

    def wcost(b):
        mem = list(by[b])
        if not mem:
            return 1e9
        w, _ = width_of(p, mem)
        return w

    wid = [wcost(b) if by[b] else 0.0 for b in range(k)]

    improved = 0
    order = list(range(n))
    rnd.shuffle(order)
    for c in order:
        a = cur[c]
        if len(by[a]) <= 1:
            continue
        nets = p.cell_hedges[c]
        # 试所有目标板，估算引脚增量
        bestmove = None
        for b in range(k):
            if b == a:
                continue
            # 估算 a/b 引脚变化
            add_a = add_b = 0
            for nm in nets:
                s = bset[nm]
                old = (len(s) > 1 or nm in p.backplane)
                ns = set(s)
                ns.discard(a)
                ns.add(b)
                if not ns:
                    continue
                # ns 是去掉 c 后的板集合（近似，忽略 c 是关键成员的边界）
                nw = (len(ns) > 1 or nm in p.backplane)
                olda = old and a in s
                newa = nw and a in ns
                oldb = old and b in s
                newb = nw and b in ns
                if olda and not newa:
                    add_a -= 1
                if oldb and not newb:
                    add_b -= 1
                if not olda and newa:
                    add_a += 1
                if not oldb and newb:
                    add_b += 1
            da = max(0, len(pin[a]) + add_a - CONN_SIG) - max(0, len(pin[a]) - CONN_SIG)
            db = max(0, len(pin[b]) + add_b - CONN_SIG) - max(0, len(pin[b]) - CONN_SIG)
            # 宽度变化
            mem_a = [x for x in by[a] if x != c]
            mem_b = list(by[b]) + [c]
            wa = width_of(p, mem_a)[0] if mem_a else 0.0
            wb = width_of(p, mem_b)[0]
            dw = 0.0
            if wa > UW:
                dw += (wa / UW - 1.0) * 30
            if wb > UW:
                dw += (wb / UW - 1.0) * 30
            prev = 0.0
            if wid[a] > UW:
                prev += (wid[a] / UW - 1.0) * 30
            if wid[b] > UW:
                prev += (wid[b] / UW - 1.0) * 30
            gain = (da + db) * 3.0 + (dw - prev) * 10.0
            if bestmove is None or gain < bestmove[0]:
                bestmove = (gain, b, mem_a, mem_b)
        if bestmove and bestmove[0] < -1e-9:
            _g, b, mem_a, mem_b = bestmove
            by[a].discard(c)
            by[b].add(c)
            cur[c] = b
            for nm in nets:
                s = bset[nm]
                s.discard(a)
                s.add(b)
                # 重算该网真实板集合
                bset[nm] = {cur[x] for x in p.hedges[nm]}
            pin[a] = set()
            pin[b] = set()
            for nm, s in bset.items():
                if len(s) > 1 or nm in p.backplane:
                    if a in s:
                        pin[a].add(nm)
                    if b in s:
                        pin[b].add(nm)
            wid[a] = width_of(p, list(by[a]))[0] if by[a] else 0.0
            wid[b] = width_of(p, list(by[b]))[0]
            improved += 1
    return cur, improved


def solve(p, k, seeds, rounds):
    best = None
    for s in range(seeds):
        rnd = random.Random(31337 + s * 163 + k * 29)
        o = seed_grow(p, k, rnd)
        for _ in range(rounds):
            o, imp = fm_pass(p, o, k, rnd)
            if imp == 0:
                break
        sc, pn, widths, fits, by = score(p, o, k)
        key = (max(0, max(pn) - CONN_SIG), sum(max(0, 1 - 0) for _ in []) if False else
               max(0.0, max(widths) / UW - 1.0), sum(pn), max(pn))
        if best is None or key < best[0]:
            best = (key, list(o), pn, widths, fits, by)
    return best


def main():
    p = load()
    ks = [int(x) for x in (sys.argv[1:] or ["8", "9", "10"])]
    results = {}
    for k in ks:
        key, o, pn, widths, fits, by = solve(p, k, 6, 12)
        results[k] = (key, o, pn, widths, fits, by)
        out("k=%2d  最大引脚 %3d/54  总引脚 %4d  最大占宽 %5.0f%%  超宽板 %d  %s"
            % (k, max(pn), sum(pn), 100 * max(widths) / UW,
               sum(1 for f in fits if not f),
               " ".join("%d/%d" % (x, round(100 * y / UW)) for x, y in zip(pn, widths))))
        sys.stdout.flush()

    pick = None
    for k in sorted(results):
        key, o, pn, widths, fits, by = results[k]
        if max(pn) <= CONN_SIG and all(fits):
            pick = k
            break
    if pick is None:
        pick = min(results, key=lambda k: results[k][0])
        out("!! 无可行解，取最优 k=%d" % pick)

    key, owner, pn, widths, fits, by = results[pick]
    out("")
    out("=" * 88)
    out("选定 B04 -> %d 张板   最大引脚 %d/54   总引脚 %d   最大占宽 %.0f%%"
        % (pick, max(pn), sum(pn), 100 * max(widths) / UW))
    out("=" * 88)

    dev, ics = p.dev, p.ics
    res = {"group": "B04", "parts": pick,
           "total_pins": sum(pn), "max_pin": max(pn), "boards": []}
    for b in range(pick):
        mem = sorted(by.get(b, []))
        srcs = collections.Counter(dev[ics[c]]["board"] for c in mem)
        types = collections.Counter(dev[ics[c]]["fp"] for c in mem)
        out("")
        out("板%-2d IC %2d  引脚 %2d/54  占宽 %.0f/%.0f  LED %2d  背面件 %2d"
            % (b + 1, len(mem), pn[b], widths[b], UW,
               sum(p.led_cnt[c] for c in mem),
               sum(1 for g, d in enumerate(dev)
                   if d["kind"] in ("Q", "R") and owner_of(dev, p, g) == b)))
        out("     封装: %s" % " ".join("%s x%d" % (a.split('_')[0] + '/' + str(round(body_mil(a)[1])), c)
                                       for a, c in sorted(types.items(), key=lambda z: -z[1])))
        out("     来源: %s" % " ".join("%s x%d" % (a, c) for a, c in sorted(srcs.items())))
        res["boards"].append({
            "board": b + 1, "n_ic": len(mem),
            "ic_idx": mem,
            "ic_ref": [dev[ics[c]]["ref"] for c in mem],
            "ic_uid": [dev[ics[c]]["uid"] for c in mem],
            "ic_src": [dev[ics[c]]["board"] for c in mem],
            "ic_fp": [dev[ics[c]]["fp"] for c in mem],
            "led_cnt": sum(p.led_cnt[c] for c in mem),
            "pin_need": pn[b],
            "width_mil": round(widths[b], 1),
            "src_mix": dict(srcs),
        })

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUT)
    return 0


def owner_of(dev, p, g):
    # 辅助：原板内器件 -> 所属板（由 IC 的 owner 决定）
    return None


if __name__ == "__main__":
    sys.exit(main())
