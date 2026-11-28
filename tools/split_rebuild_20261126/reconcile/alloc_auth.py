#!/usr/bin/env python3
"""B04 组重分配（权威版）：以真实原理图网名为准，把 IC + 随行无源件当成"单元"重新切成 N 张板。

数据源：`.work/auth/B04_model.json`（reconcile/auth_model.py 产出）
  * 网名已修正为原理图真实网名（`/B04_S07_CONV1/C1_*` / `CLK` / `DATA0` …），
    跨原板同名 = 同一物理网（经背板连通）。
  * `.work/models_all` 里的 `e9/e10` 是 PCB 本地自动编号，跨板比较无意义，已弃用。

单元（cell）= 1 片 IC + 归属它的 Q/LED/限流电阻。
约束：
  1. 每张板 64 脚连接器：4×GND + 4×+5V + 2×+VLED（10 脚），信号脚 54。
  2. 板引脚需求 = 该板触及的**背板网**（原 6 张板连接器上的网，必须继续引到连接器）
                 ∪ 跨到别的**新板**的网。
  3. 正面面积：IC 本体 + LED（LED 固定在正面最右一条带）；背面：Q + R。
输出 `.work/auth/B04_alloc.json`。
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
LED_BAND_W = 260.0          # 正面最右 LED 竖条带宽度（mil）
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


def load():
    M = json.load(open(MODEL, encoding="utf-8"))
    dev, own, dp, nets = M["devices"], M["owner"], M["dev_pins"], M["nets"]

    # ---- IC 单元 ----
    ics = [g for g, d in enumerate(dev) if d["kind"] == "IC"]
    cell_of_ic = {g: i for i, g in enumerate(ics)}
    ncell = len(ics)

    # 无主无源件（1 个无引脚的 R1）挂到同原板第一片 IC
    free = [g for g, d in enumerate(dev) if own[g] < 0 and d["kind"] in ("R", "Q", "LED")]
    for g in free:
        b = dev[g]["board"]
        for i, gi in enumerate(ics):
            if dev[gi]["board"] == b:
                own[g] = gi
                break

    # ---- 器件 -> 单元 ----
    cell_of_dev = {}
    for g, d in enumerate(dev):
        if d["kind"] == "IC":
            cell_of_dev[g] = cell_of_ic[g]
        elif own[g] >= 0:
            cell_of_dev[g] = cell_of_ic[own[g]]

    # ---- 面积 ----
    front = [0.0] * ncell        # IC 本体
    led_front = [0.0] * ncell    # LED 本体（正面右侧带）
    back = [0.0] * ncell         # Q + R
    led_cnt = [0] * ncell
    for g, d in enumerate(dev):
        c = cell_of_dev.get(g)
        if c is None:
            continue
        w, h = body_mil(d["fp"])
        a = w * h
        if d["kind"] == "IC":
            front[c] += a
        elif d["kind"] == "LED":
            led_front[c] += a
            led_cnt[c] += 1
        else:
            back[c] += a
    ic_body = [body_mil(dev[gi]["fp"]) for gi in ics]

    # ---- 网 -> 单元成员 ----
    cell_nets = [[] for _ in range(ncell)]      # cell -> [(net, pin)]
    net_cells = collections.defaultdict(set)
    net_backplane = set()                        # 原板连接器上的网
    net_dev_cnt = collections.Counter()
    for n, mem in nets.items():
        if n in PWR:
            continue
        cs = set()
        for g, p in mem:
            if dev[g]["kind"] == "CONN":
                net_backplane.add(n)
                continue
            net_dev_cnt[n] += 1
            c = cell_of_dev.get(g)
            if c is None:
                continue
            cs.add(c)
            cell_nets[c].append((n, p))
        if cs:
            net_cells[n] = cs
    # 只保留真正连接两片以上单元的网（或在背板上的网）
    active = {n: cs for n, cs in net_cells.items()
              if len(cs) >= 2 or n in net_backplane}
    for c in range(ncell):
        cell_nets[c] = [(n, p) for n, p in cell_nets[c] if n in active]

    out("单元 (IC) 数: %d" % ncell)
    out("有效信号网: %d   其背板网: %d" % (len(active), len(net_backplane & set(active))))
    out("正面本体总面积 %.1f in2  (IC %.1f + LED %.1f)   背面 %.1f in2"
        % ((sum(front) + sum(led_front)) / 1e6, sum(front) / 1e6,
           sum(led_front) / 1e6, sum(back) / 1e6))
    return dict(dev=dev, ics=ics, ncell=ncell, cell_of_dev=cell_of_dev,
                front=front, led_front=led_front, back=back, led_cnt=led_cnt,
                ic_body=ic_body, cell_nets=cell_nets, active=active,
                backplane=net_backplane & set(active), own=own)


def colpack(ic_body, members, gap, usable_w):
    """真实列装箱：竖放，列宽 = 本体短边。返回 (列数, 总宽, 最高列高)。"""
    by = collections.defaultdict(list)
    for i in members:
        w, h = ic_body[i]
        cw, ch = (h, w) if h <= w else (w, h)
        by[(round(cw, 1), round(ch, 1))].append(i)
    ncol = 0
    tw = 0.0
    hmax = 0.0
    for (cw, ch), lst in sorted(by.items(), key=lambda z: -z[0][0]):
        per = max(1, int((UH + gap) // (ch + gap)))
        c = math.ceil(len(lst) / per)
        ncol += c
        tw += c * cw
        hmax = max(hmax, min(len(lst), per) * ch + (min(len(lst), per) - 1) * gap)
    tw += gap * (ncol - 1) if ncol > 1 else 0
    return ncol, tw, hmax


def evaluate(P, owner, k):
    """返回 (每板跨网数, 每板引脚需求, 每板最少板数, 面积)。"""
    # 单元 -> 板
    net_boards = collections.defaultdict(set)
    for n, cs in P["active"].items():
        for c in cs:
            net_boards[n].add(owner[c])
    cross = [0] * k
    pin_need = [0] * k
    for n, bs in net_boards.items():
        for b in bs:
            need = (len(bs) > 1) or (n in P["backplane"])
            if need:
                pin_need[b] += 1
            if len(bs) > 1:
                cross[b] += 1
    by = collections.defaultdict(list)
    for c in range(P["ncell"]):
        by[owner[c]].append(c)
    util = []
    fit = []
    for b in range(k):
        mem = by.get(b, [])
        if not mem:
            util.append(0.0)
            fit.append(True)
            continue
        ncol, tw, _h = colpack(P["ic_body"], mem, GAP, UW)
        # 正面：IC 列 + 右侧 LED 带
        fw = tw + LED_BAND_W + GAP
        util.append(fw / UW)
        fit.append(fw <= UW + 1e-9)
    return cross, pin_need, util, fit, by


def grow(P, k, rnd):
    """按连接强度种子生长，并在装不下时改投。"""
    n = P["ncell"]
    adj = [collections.Counter() for _ in range(n)]
    for net, cs in P["active"].items():
        cs = list(cs)
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                adj[cs[i]][cs[j]] += 1
                adj[cs[j]][cs[i]] += 1
    deg = [sum(adj[i].values()) for i in range(n)]
    order = sorted(range(n), key=lambda i: -deg[i])
    owner = [-1] * n
    seeds = []
    for c in order:
        if len(seeds) >= k:
            break
        if all(c not in adj[s] for s in seeds):
            seeds.append(c)
    while len(seeds) < k:
        for c in order:
            if c not in seeds:
                seeds.append(c)
                break
    for pi, s in enumerate(seeds[:k]):
        owner[s] = pi
    while True:
        left = [i for i in range(n) if owner[i] < 0]
        if not left:
            break
        cnt = collections.Counter(owner)
        pi = min(range(k), key=lambda x: cnt.get(x, 0))
        best, bs = None, None
        for i in left:
            s = sum(adj[i][j] for j in range(n) if owner[j] == pi)
            sc = (-s, -deg[i])
            if bs is None or sc < bs:
                bs, best = sc, i
        owner[best] = pi
    return owner


def cost(P, owner, k):
    cross, pin_need, util, fit, by = evaluate(P, owner, k)
    pen = 0.0
    for b in range(k):
        if not by.get(b):
            pen += 20000
            continue
        pen += max(0, pin_need[b] - CONN_SIG) * 2000
        if util[b] > 1.0:
            pen += (util[b] - 1.0) * 20000
    bal = (max(util) - min(util)) * 200
    return pen + sum(cross) / 2.0 + bal, cross, pin_need, util, fit


def refine(P, owner, k, rnd, iters):
    cur = list(owner)
    best, *_ = cost(P, cur, k)
    for _ in range(iters):
        i = rnd.randrange(P["ncell"])
        a = cur[i]
        b = rnd.randrange(k)
        if a == b or not any(x == a for x in cur if True) and False:
            continue
        cur[i] = b
        sc, *_ = cost(P, cur, k)
        if sc <= best or rnd.random() < 0.002:
            best = sc
        else:
            cur[i] = a
    return cur


def main():
    P = load()
    results = {}
    for k in (8, 9, 10, 11, 12):
        best = None
        for s in range(8):
            rnd = random.Random(4242 + s * 97 + k * 13)
            o = grow(P, k, rnd)
            o = refine(P, o, k, rnd, 4000)
            sc, cross, pin, util, fit = cost(P, o, k)
            key = (max(0, max(pin) - CONN_SIG) if pin else 0,
                   max(0, max(util) - 1.0) * 1000,
                   sum(cross), max(pin))
            if best is None or key < best[0]:
                best = (key, list(o), cross, pin, util, fit)
        results[k] = best
        key, o, cross, pin, util, fit = best
        out("k=%2d  最大引脚需求 %3d/54  最大占宽 %5.0f%%  总跨网 %4d  全部装下=%s  尺寸 %s"
            % (k, max(pin), 100 * max(util), sum(cross),
               all(fit), [round(100 * u) for u in util]))
        sys.stdout.flush()

    # 选：引脚不超 54、全部装下的最小 k
    pick = None
    for k in sorted(results):
        key, o, cross, pin, util, fit = results[k]
        if max(pin) <= CONN_SIG and all(fit):
            pick = k
            break
    if pick is None:
        pick = min(results)
        out("!! 没有满足全部约束的 k，退化到 k=%d" % pick)

    key, owner, cross, pin, util, fit = results[pick]
    out("")
    out("=" * 84)
    out("选定 B04 -> %d 张板   最大引脚 %d/54   最大占宽 %.0f%%"
        % (pick, max(pin), 100 * max(util)))
    out("=" * 84)

    dev = P["dev"]
    ics = P["ics"]
    by = collections.defaultdict(list)
    for c in range(P["ncell"]):
        by[owner[c]].append(c)

    res = {"group": "B04", "parts": pick, "boards": []}
    for b in range(pick):
        mem = sorted(by.get(b, []))
        types = collections.Counter(dev[ics[c]]["name"] for c in mem)
        srcs = collections.Counter(dev[ics[c]]["board"] for c in mem)
        leds = sum(P["led_cnt"][c] for c in mem)
        ncol, tw, _h = colpack(P["ic_body"], mem, GAP, UW)
        out("")
        out("板%-2d IC %2d  列 %d  占宽 %.0f/%0.0f  LED %2d  信号脚 %2d  跨网 %2d"
            % (b + 1, len(mem), ncol, tw + LED_BAND_W, UW, leds, pin[b], cross[b]))
        out("     型号: %s" % " ".join("%s x%d" % (a, c) for a, c in
                                       sorted(types.items(), key=lambda z: -z[1])[:6]))
        out("     来源: %s" % " ".join("%s x%d" % (a, c) for a, c in sorted(srcs.items())))
        res["boards"].append({
            "board": b + 1,
            "n_ic": len(mem),
            "ic_idx": mem,
            "ic_ref": [dev[ics[c]]["ref"] for c in mem],
            "ic_uid": [dev[ics[c]]["uid"] for c in mem],
            "ic_src": [dev[ics[c]]["board"] for c in mem],
            "types": dict(types),
            "led_cnt": leds,
            "width_mil": round(tw + LED_BAND_W, 1),
            "pin_need": pin[b],
            "cross": cross[b],
        })

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
