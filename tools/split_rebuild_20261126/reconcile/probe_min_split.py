#!/usr/bin/env python3
"""严格检验：B04 每张原板能否只切 2 份、或最少的份数，且每份引脚 <= 54、宽度达标。

方法：不依赖"序列连续段"这种限制，直接在超图上做**局部搜索 + 多次重启**，
目标函数就是 max(pin_need) 和宽度，必要时上升到 3/4 份。

若这里证不出 2 份可行，则 15 板之类的数字才有依据；若能证出，说明我前面的
序列 DP 太弱，必须改。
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

CONN_SIG = a5.CONN_SIG
UW = a5.UW


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def part_cost(p, members, assign, k, target):
    """assign: cell -> 0..k-1。返回 (max_pin, pins, widths, feasible)。"""
    owner = assign
    # 每条本板网在各片的分布
    local = [nm for nm in {n for c in members for n in p.cell_h[c]}
             if p.hedge[nm][0] <= set(members)]
    cut = collections.defaultdict(set)
    for nm in local:
        bs = {owner[c] for c in p.hedge[nm][0]}
        if len(bs) > 1:
            for b in bs:
                cut[b].add(nm)
    pins, widths = [], []
    for b in range(k):
        mem = [c for c in members if owner[c] == b]
        if not mem:
            return (10 ** 6), [], [], False
        bp_n = {nm for c in mem for nm in p.cell_h[c] if nm in p.bp}
        pins.append(len(bp_n | cut[b]))
        widths.append(a5.width(p, mem))
    feas = (max(pins) <= CONN_SIG and max(widths) <= UW * target)
    return max(pins), pins, widths, feas


def search(p, members, k, target, restarts=60, iters=8000, seed=0):
    rnd = random.Random(seed)
    members = list(members)
    n = len(members)
    if n < k:
        return None
    best = None
    for _r in range(restarts):
        assign = {}
        # 初始：随机均衡
        order = members[:]
        rnd.shuffle(order)
        for i, c in enumerate(order):
            assign[c] = i % k
        cur = part_cost(p, members, assign, k, target)
        cur_sc = cur[0] * 1000 + (0 if cur[3] else 500000)
        for _ in range(iters):
            c = rnd.choice(members)
            a = assign[c]
            b = rnd.randrange(k)
            if a == b:
                continue
            if sum(1 for x in members if assign[x] == a) <= 1:
                continue
            assign[c] = b
            nc = part_cost(p, members, assign, k, target)
            sc = nc[0] * 1000 + (0 if nc[3] else 500000)
            # 轻微鼓励宽度均衡
            if nc[2]:
                sc += (max(nc[2]) - min(nc[2])) / UW * 50
            if sc <= cur_sc:
                cur, cur_sc = nc, sc
            else:
                assign[c] = a
        if best is None or cur_sc < best[0]:
            best = (cur_sc, dict(assign), cur)
    return best


def main():
    p = a5.load()
    groups = collections.defaultdict(list)
    for c in range(p.n):
        groups[p.src[c]].append(c)
    target = float(os.environ.get("TARGET_UTIL", "0.62"))

    out("严格搜索：每张原板最少切几份才能满足 引脚<=54 且 宽度<=%.0f%%" % (100 * target))
    out("")
    out("%-13s %3s %6s | %s" % ("原板", "IC", "宽%", "k=2 / k=3 / k=4 的最小 max_pin（! = 可行）"))
    total = 0
    detail = {}
    for b in sorted(groups):
        mem = groups[b]
        w0 = a5.width(p, mem)
        row = []
        kmax = 4
        for k in range(2, kmax + 1):
            if len(mem) < k:
                row.append(None)
                continue
            r = search(p, mem, k, target, restarts=40, iters=6000,
                       seed=hash((b, k)) & 0xffff)
            row.append(r)
        # 选最小可行 k
        pick = None
        for i, r in enumerate(row):
            if r and r[2][3]:
                pick = i + 2
                break
        if pick is None:
            pick = 1
        total += pick
        best_txt = "  ".join(
            ("k=%d maxpin=%3d %s %s" % (i + 2, r[2][0],
                                        str(r[2][1]),
                                        "可行" if r[2][3] else "不可"))
            if r else "k=%d -" % (i + 2) for i, r in enumerate(row))
        out("%-13s %3d %5.0f%% | %s  => %d 份"
            % (b, len(mem), 100 * w0 / UW, best_txt, pick))
        detail[b] = {"k": pick,
                     "rows": [None if r is None else
                              {"max_pin": r[2][0], "pins": r[2][1],
                               "widths": [round(x, 1) for x in r[2][2]],
                               "feasible": r[2][3]} for r in row]}
        sys.stdout.flush()

    out("")
    out("最少总板数 = %d" % total)
    json.dump({"total": total, "detail": detail},
              open(os.path.join(ROOT, ".work", "auth", "min_split_probe.json"),
                   "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
