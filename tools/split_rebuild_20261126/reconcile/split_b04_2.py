#!/usr/bin/env python3
"""B04-2_CONV1 拆分分析：找出跨板网络最少的 2 分/3 分方案。

约束（来自项目定义）：
  * 每块新板 100 x 82 mm，只有一个 64 脚连接器
  * 连接器必须留 2xVLED + 4xGND + 4x+5V = 10 脚
  * 因此可用于跨板信号的最多 54 脚
  * 电源网（GND/+5V/+VLED）**不算**跨板信号 —— 每块板自己从连接器取电

方法：
  * 用 IC-IC 连接权重做图划分
  * 目标：最小化跨板**网络数**（不是权重）
  * 用多起点贪心 + 局部搜索（Kernighan-Lin 风格）
  * 输出每个方案的跨网络清单，供连接器分配

用法：
  python -I reconcile/split_b04_2.py --model .work/B04-2_model2.json
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import random
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


PWR = ("GND", "+5V", "+VLED")
CONN_SIGNAL_PINS = 54          # 64 - (2+4+4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=2, help="要拆成几块")
    ap.add_argument("--seeds", type=int, default=400)
    a = ap.parse_args()

    M = json.load(open(a.model, encoding="utf-8"))
    ics = [d for d in M["devs_pad"] if d["npin"] >= 14 and d["npin"] != 64]
    names = [d["des"] for d in ics]
    npin = {d["des"]: d["npin"] for d in ics}
    area = {d["des"]: d["pw"] * d["ph"] for d in ics}
    idx = set(names)

    # 信号网 -> 参与的 IC 集合
    signets = {}
    for nm, mem in M["nets"].items():
        if nm in PWR:
            continue
        ds = {x for x, p in mem if x in idx}
        if len(ds) >= 2:
            signets[nm] = ds

    out("板 %s   IC %d 片   信号网 %d 个"
        % (M.get("uuid", "?"), len(names), len(signets)))
    out("连接器可用信号脚 %d" % CONN_SIGNAL_PINS)
    out("")
    out("=== IC 规模 ===")
    for d in sorted(ics, key=lambda z: -area[z["des"]]):
        out("  %-9s %2d脚  本体 %6.1f x %6.1f mil"
            % (d["des"], d["npin"], d["pw"], d["ph"]))

    def cut_of(assign):
        """assign: {des: board} -> (跨板网络数, 跨板网络清单, 各板面积)"""
        cross = []
        for nm, ds in signets.items():
            bs = {assign[d] for d in ds}
            if len(bs) > 1:
                cross.append(nm)
        ar = collections.Counter()
        cnt = collections.Counter()
        for d in names:
            ar[assign[d]] += area[d]
            cnt[assign[d]] += 1
        return len(cross), cross, ar, cnt

    def solve(k, seed):
        rnd = random.Random(seed)
        # 初始：按面积均衡随机分配
        order = sorted(names, key=lambda d: -area[d])
        assign = {}
        tot = sum(area.values())
        load = collections.Counter()
        for d in order:
            cands = sorted(range(k), key=lambda b: load[b])
            # 前 1/3 概率随机挑一个较空的
            if rnd.random() < 0.35:
                b = rnd.choice(cands[:max(1, k // 2 + 1)])
            else:
                b = cands[0]
            assign[d] = b
            load[b] += area[d]

        cur = dict(assign)
        c, cross, ar, cnt = cut_of(cur)
        best = (c, dict(cur), cross, ar, cnt)
        for _ in range(20000):
            d = rnd.choice(names)
            old = cur[d]
            nb = rnd.randrange(k)
            if nb == old:
                continue
            cur[d] = nb
            c2, cross2, ar2, cnt2 = cut_of(cur)
            # 允许面积不均衡但给惩罚
            imb = max(ar2.values()) / (sum(ar2.values()) / k)
            score2 = c2 + max(0.0, imb - 1.6) * 40
            c1, cross1, ar1, cnt1 = best[0], None, ar, cnt
            imb1 = max(ar.values()) / (sum(ar.values()) / k)
            score1 = c1 + max(0.0, imb1 - 1.6) * 40
            if score2 <= score1:
                best = (c2, dict(cur), cross2, ar2, cnt2)
                ar, cnt, c = ar2, cnt2, c2
            else:
                cur[d] = old
        return best

    best = None
    for s in range(a.seeds):
        r = solve(a.k, s * 7 + 1)
        if best is None or r[0] < best[0]:
            best = r
    c, assign, cross, ar, cnt = best

    out("\n=== %d 分方案（最优跨板网络 %d 个）===" % (a.k, c))
    for b in range(a.k):
        mem = sorted([d for d in names if assign[d] == b],
                     key=lambda z: -area[z])
        out("\n  板%d: %d 片, 本体面积 %.0f mil2 (%.1f mm2)"
            % (b + 1, len(mem), ar[b], ar[b] / 39.37 ** 2))
        out("       %s" % ",".join(mem))

    out("\n跨板网络清单 (%d 个, 连接器信号脚上限 %d):"
        % (c, CONN_SIGNAL_PINS))
    over = c > CONN_SIGNAL_PINS
    for nm in sorted(cross):
        out("   %s" % nm)
    out("\n%s" % ("!! 超限 %d 个" % (c - CONN_SIGNAL_PINS) if over
                   else "OK 在连接器容量内（剩余 %d 脚）" % (CONN_SIGNAL_PINS - c)))

    json.dump({"k": a.k, "cut": c, "assign": assign,
               "cross": sorted(cross),
               "area": {k2: v for k2, v in ar.items()},
               "count": {k2: v for k2, v in cnt.items()}},
              open(".work/B04-2_split%d.json" % a.k, "w", encoding="utf-8",
                   newline="\n"), ensure_ascii=False, indent=1)
    out("\n-> .work/B04-2_split%d.json" % a.k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
