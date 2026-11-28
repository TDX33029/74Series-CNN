#!/usr/bin/env python3
"""B04 组重分配：161 片 IC 池化后重新分到 N 张板。

前提（用户已明确）：
  * 六层板，Inner 层交替铺铜 GND / +5V，过孔保证连通 =>
    **电源不需要 25mil 走线**，通道只承载信号。
  * 允许横竖混排。
  * 判据必须是"真实能摆下 + 有信号通道"，不是面积百分比。

板数确定方式：
  用真实列装箱（竖放，列宽=本体短边，列高=本体长边）算出最少列数与总宽，
  总宽 / 板可用宽 = 理论最少板数。再按需加 1 张留通道裕量。

聚类：
  * 目标：最小化**跨板网络数**（net-cut），不是边权
  * 硬约束：每张板跨网 <= 54、每张板能实际装箱
  * 种子生长 + 单点移动精修

用法：
  python -I reconcile/alloc_b04.py
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import sys

PWR = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
UW = 3937.0 - 2 * 25 - 215        # 3672
UH = 3228.35 - 2 * 25             # 3178.35
CONN_SIG = 54
MODELS = ".work/models_all"
PREFIX = "B04"


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR


def load():
    cids, body, tag, src = [], [], [], []
    nets = []
    for f in sorted(os.listdir(MODELS)):
        if not (f.startswith(PREFIX) and f.endswith(".json")):
            continue
        r = json.load(open(os.path.join(MODELS, f), encoding="utf-8"))
        bn = r["name"]
        local = {}
        for d in r["devs"]:
            if d["npin"] < 14 or d["npin"] == 64:
                continue
            g = len(cids)
            local[d["cid"]] = g
            cids.append(d["cid"])
            body.append((d["body_w"], d["body_h"]))
            tag.append(d["tag"])
            src.append(bn)
        for nm, mem in r["nets"].items():
            if is_pwr(nm):
                continue
            ms = [local[c] for c, _ in mem if c in local]
            if len(ms) >= 2:
                nets.append(ms)
    return cids, body, tag, src, nets


def colpack(body, members, gap):
    """真实列装箱。返回 (列数, 总宽, 最高列高)。竖放：列宽=短边。"""
    by = collections.defaultdict(list)
    for i in members:
        w, h = body[i]
        cw, ch = (h, w) if h <= w else (w, h)     # 短边做列宽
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


def fit_cols(body, members, gap):
    """以列为单位装箱到板宽，返回需要几张板。"""
    by = collections.defaultdict(list)
    for i in members:
        w, h = body[i]
        cw, ch = (h, w) if h <= w else (w, h)
        by[(round(cw, 1), round(ch, 1))].append(i)
    cols = []          # [(cw, ch, count)]
    for (cw, ch), lst in sorted(by.items(), key=lambda z: -z[0][0]):
        per = max(1, int((UH + gap) // (ch + gap)))
        for k in range(math.ceil(len(lst) / per)):
            cnt = min(per, len(lst) - k * per)
            cols.append((cw, ch, cnt))
    # 首次适应递减：按列宽降序放进板
    cols.sort(key=lambda z: -z[0])
    boards = []
    for cw, ch, cnt in cols:
        placed = False
        for b in boards:
            if b["w"] + cw + gap <= UW + 1e-9:
                b["w"] += cw + gap
                b["cols"] += 1
                placed = True
                break
        if not placed:
            boards.append({"w": cw + gap, "cols": 1})
    return len(boards), boards


def cross_of(owner, nets, k):
    c = [0] * k
    for ms in nets:
        own = {owner[m] for m in ms}
        if len(own) > 1:
            for o in own:
                c[o] += 1
    return c


def grow(body, nets, n, k, rnd, gap):
    """种子生长。优先吸收共网最多的芯片。"""
    adj = [collections.Counter() for _ in range(n)]
    for ms in nets:
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                adj[ms[i]][ms[j]] += 1
                adj[ms[j]][ms[i]] += 1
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
    while any(o < 0 for o in owner):
        left = [i for i in range(n) if owner[i] < 0]
        # 选当前片数最少的分区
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


def refine(body, nets, owner, k, rnd, iters, gap):
    cur = list(owner)
    net_of = collections.defaultdict(list)
    for ni, ms in enumerate(nets):
        for m in ms:
            net_of[m].append(ni)

    def dcut(i, newp):
        old = cur[i]
        if old == newp:
            return 0
        b = a = 0
        for ni in net_of[i]:
            ms = nets[ni]
            f = cur[ms[0]]
            if any(cur[m] != f for m in ms[1:]):
                b += 1
            cur[i] = newp
            f2 = cur[ms[0]]
            if any(cur[m] != f2 for m in ms[1:]):
                a += 1
            cur[i] = old
        return a - b

    def nboards(c):
        by = collections.defaultdict(list)
        for i in range(len(cur)):
            by[c[i]].append(i)
        worst = 0
        for pi, mem in by.items():
            if not mem:
                worst += 1
                continue
            _, tw, _ = colpack(body, mem, gap)
            if tw > UW + 1e-9:
                worst += 1 + int((tw - UW) / UW)
        return worst

    curc = cross_of(cur, nets, k)
    over = sum(max(0, x - CONN_SIG) for x in curc)
    nb = nboards(cur)
    best_score = over * 1000 + sum(curc) + nb * 200
    for _ in range(iters):
        i = rnd.randrange(len(cur))
        a = cur[i]
        b = rnd.randrange(k)
        if a == b:
            continue
        d = dcut(i, b)
        if d <= 0 or rnd.random() < 0.002:
            cur[i] = b
            curc = cross_of(cur, nets, k)
            over = sum(max(0, x - CONN_SIG) for x in curc)
            nb = nboards(cur)
            sc = over * 1000 + sum(curc) + nb * 200
            if sc <= best_score:
                best_score = sc
            else:
                cur[i] = a
                curc = cross_of(cur, nets, k)
    return cur


def main():
    cids, body, tag, src, nets = load()
    n = len(cids)
    out("B04 组: %d 片 IC, %d 个信号网" % (n, len(nets)))
    out("板可用 %.0f x %.0f mil" % (UW, UH))
    out("")

    # 理论最少板数（列装箱）
    for gap in (10, 20, 30, 40):
        nb, bs = fit_cols(body, list(range(n)), gap)
        out("  通道间隙 %2d mil -> 列装箱需 %d 张板" % (gap, nb))
    out("")

    GAP = 30.0
    nb0, _ = fit_cols(body, list(range(n)), GAP)
    out("采用通道间隙 %.0f mil，理论最少 %d 张" % (GAP, nb0))
    out("")

    results = {}
    for k in range(nb0, nb0 + 4):
        best = None
        for s in range(6):
            rnd = random.Random(900 + s * 71 + k)
            o = grow(body, nets, n, k, rnd, GAP)
            o = refine(body, nets, o, k, rnd, 6000, GAP)
            cr = cross_of(o, nets, k)
            over = sum(max(0, x - CONN_SIG) for x in cr)
            sc = over * 1000 + sum(cr)
            if best is None or sc < best[0]:
                best = (sc, list(o), cr)
        sc, owner, cr = best
        by = collections.defaultdict(list)
        for i in range(n):
            by[owner[i]].append(i)
        boards = []
        okall = True
        for pi in range(k):
            mem = sorted(by.get(pi, []))
            ncol, tw, hmax = colpack(body, mem, GAP)
            ok = tw <= UW + 1e-9
            if not ok:
                okall = False
            boards.append({"ics": len(mem), "cols": ncol, "w": round(tw, 1),
                           "cross": cr[pi], "fit": ok, "mem": mem})
        results[k] = (cr, boards, okall)
        out("k=%2d  最大跨网 %3d  平均利用率 %4.0f%%  全部装得下=%s"
            % (k, max(cr), 100 * sum(b["w"] for b in boards) / (k * UW), okall))
        tests = " ".join("板%d:%d片/%d跨/%s" % (i + 1, b["ics"], b["cross"],
                                               "OK" if b["fit"] else "超")
                         for i, b in enumerate(boards))
        out("      %s" % tests)
        sys.stdout.flush()

    # 选：最大跨网 <= 54 且全部装得下的最小 k
    pick = None
    for k in sorted(results):
        cr, boards, ok = results[k]
        if ok and max(cr) <= CONN_SIG:
            pick = k
            break
    if pick is None:
        for k in sorted(results):
            cr, boards, ok = results[k]
            if ok:
                pick = k
                break
    if pick is None:
        out("!! 无可行 k")
        return 2

    cr, boards, ok = results[pick]
    out("")
    out("=" * 90)
    out("选定: B04 组 -> %d 张板   最大跨网 %d   全部可装箱" % (pick, max(cr)))
    out("=" * 90)
    res = {"group": "B04", "parts": pick, "max_cross": max(cr),
           "boards": []}
    for i, b in enumerate(boards):
        mem = b["mem"]
        tags = collections.Counter(tag[m] for m in mem)
        srcc = collections.Counter(src[m] for m in mem)
        out("")
        out("板%d: %d 片 IC   %d 列  占宽 %.0f/%0.f mil   跨板网 %d"
            % (i + 1, b["ics"], b["cols"], b["w"], UW, b["cross"]))
        out("  型号: %s" % " ".join("%s x%d" % (a, c)
                                   for a, c in sorted(tags.items(), key=lambda z: -z[1])))
        out("  来源: %s" % " ".join("%s x%d" % (a, c)
                                   for a, c in sorted(srcc.items())))
        out("  器件: %s" % ",".join(cids[m] for m in mem))
        res["boards"].append({"board": i + 1, "n": b["ics"],
                              "cols": b["cols"], "width": b["w"],
                              "cross": b["cross"],
                              "types": dict(tags), "src": dict(srcc),
                              "des": [cids[m] for m in mem],
                              "tags": [tag[m] for m in mem]})

    os.makedirs(".work/alloc", exist_ok=True)
    json.dump(res, open(".work/alloc/B04.json", "w", encoding="utf-8",
                        newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> .work/alloc/B04.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
