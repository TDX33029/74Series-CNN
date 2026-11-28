#!/usr/bin/env python3
"""B04-B10 全部 31 块板的拆分规划（快速版）。

判定基准（实测校准）：
  可用区 = (3937-2x25-215) x (3228.35-2x25) = 3672 x 3178 = 11,670,901 mil2
  "膨胀面积" = Σ(本体宽+g)*(本体高+g),g=20mil（芯片四周各留 20mil 走线通道）
  这是能否布线的真实判据：
    膨胀 < 85%  -> 单板可行
    85~95%      -> 勉强，需精心摆放
    > 95%       -> 必须拆（物理上放不进通道）

拆分算法（快）：
  1. 用"连接权重"建图（IC-IC 共网数）
  2. 目标: 最小化跨板网络数（不是权重），因为连接器只有 54 个信号脚
  3. 用多层 KL 二分：先按权重做谱二分近似，再用贪心 + 局部交换
  4. 每轮切完检查两块各自的膨胀面积 < 85%

输出: .work/plans_all/<board>.json

用法:
  python -I reconcile/plan_split_fast.py --models .work/models_all --out .work/plans_all
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import os
import sys

PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
CONN_SIG = 54
USABLE_W = 3937.0 - 2 * 25 - 215
USABLE_H = 3228.35 - 2 * 25
CAP = USABLE_W * USABLE_H
GAP_CH = 20.0          # 走线通道
TH_OK = 0.85           # 膨胀面积 < 85% 认为单板可行
TH_HARD = 0.95         # > 95% 必须拆


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


def infl(devs, g=GAP_CH):
    return sum((d["body_w"] + g) * (d["body_h"] + g) for d in devs)


def load_board(path):
    r = json.load(open(path, encoding="utf-8"))
    ics = [d for d in r["devs"] if d["npin"] >= 14 and d["npin"] != 64]
    by = {d["cid"]: d for d in ics}
    nets = {}
    for nm, mem in r["nets"].items():
        if is_pwr(nm):
            continue
        ds = sorted({c for c, p in mem if c in by})
        if len(ds) >= 2:
            nets[nm] = ds
    return r, ics, by, nets


def build_weight(ics, nets):
    """IC 共网权重（排除电源）。"""
    w = collections.Counter()
    for nm, ds in nets.items():
        for a, b in itertools.combinations(sorted(ds), 2):
            w[(a, b)] += 1
    return w


def cross_count(groups, nets):
    """每个组的跨组网络数（相对于其他所有组）。"""
    res = []
    for i, g in enumerate(groups):
        s = set(g)
        others = set()
        for j, h in enumerate(groups):
            if j != i:
                others |= set(h)
        c = 0
        for nm, ds in nets.items():
            has_in = any(d in s for d in ds)
            has_out = any(d in others for d in ds)
            if has_in and has_out:
                c += 1
        res.append(c)
    return res


def best_split_two(devs, nets, wt, tries=60):
    """把一个 IC 集合切成两块，跨网最少且两侧都能装。

    快速做法：按权重图的重心做种子划分，再用单点移动做局部优化。
    """
    cids = [d["cid"] for d in devs]
    n = len(cids)
    if n < 2:
        return None
    by = {d["cid"]: d for d in devs}
    A_all = sum(infl([d]) for d in devs)

    def evaluate(groupA):
        sa = set(groupA)
        sb = set(cids) - sa
        if not sa or not sb:
            return (1e9, 1e9, 0, 0)
        da = [by[c] for c in sa]
        db = [by[c] for c in sb]
        ia, ib = infl(da), infl(db)
        pen = 0.0
        if ia > CAP * TH_HARD:
            pen += (ia / CAP - TH_HARD) * 2000
        if ib > CAP * TH_HARD:
            pen += (ib / CAP - TH_HARD) * 2000
        # 跨网数
        c = 0
        for nm, ds in nets.items():
            ina = any(d in sa for d in ds)
            inb = any(d in sb for d in ds)
            if ina and inb:
                c += 1
        # 面积均衡（避免一边空一边爆）
        bal = abs(ia - ib) / max(ia + ib, 1)
        return (c + pen + bal * 8, c, ia, ib)

    best = None
    # 种子：按度数降序贪心，把高度数芯片放"中间"，再二分
    deg = collections.Counter()
    for (a, b), v in wt.items():
        deg[a] += v
        deg[b] += v
    order = sorted(cids, key=lambda c: -deg[c])

    for t in range(tries):
        # 随机种子划分
        import random
        rnd = random.Random(t * 31 + 7)
        A = set()
        target = A_all * (0.35 + 0.3 * rnd.random())
        cur_area = 0.0
        pool = list(order)
        rnd.shuffle(pool)
        for c in pool:
            if cur_area >= target:
                break
            A.add(c)
            cur_area += infl([by[c]])
        if not A or len(A) == n:
            continue
        s = evaluate(A)
        # 单点移动局部优化
        cur = set(A)
        cs = s[0]
        for _ in range(2000):
            c = rnd.choice(list(cur))
            nxt = set(cur)
            nxt.discard(c)
            if not nxt or len(nxt) == n:
                continue
            s2 = evaluate(nxt)
            if s2[0] <= cs:
                cur, cs = nxt, s2[0]
                continue
            # 尝试加入另一侧的一个
            out_side = [x for x in cids if x not in cur]
            if not out_side:
                continue
            d = rnd.choice(out_side)
            nxt2 = set(cur)
            nxt2.discard(c)
            nxt2.add(d)
            if not nxt2 or len(nxt2) == n:
                continue
            s3 = evaluate(nxt2)
            if s3[0] <= cs:
                cur, cs = nxt2, s3[0]
        s = evaluate(cur)
        if best is None or s[0] < best[0][0]:
            best = (s, set(cur))
    return best


def plan_board(name, ics, nets, wt, max_parts=4):
    by = {d["cid"]: d for d in ics}
    total = infl(ics)
    ratio = total / CAP
    if ratio < TH_OK:
        return {"board": name, "parts": 1, "need_split": False,
                "groups": [{"cids": [d["cid"] for d in ics],
                            "util": round(ratio, 4), "cross": 0}],
                "util": round(ratio, 4)}

    groups = [[d["cid"] for d in ics]]
    while len(groups) < max_parts:
        changed = False
        ng = []
        for g in groups:
            gd = [by[c] for c in g]
            if infl(gd) / CAP < TH_OK:
                ng.append(g)
                continue
            b = best_split_two(gd, nets, wt)
            if not b:
                ng.append(g)
                continue
            s, A = b
            g1 = sorted(A)
            g2 = [c for c in g if c not in A]
            if not g1 or not g2:
                ng.append(g)
                continue
            ng.extend([g1, g2])
            changed = True
        groups = ng
        if not changed:
            break

    cross = cross_count(groups, nets)
    gs = []
    for g, c in zip(groups, cross):
        gd = [by[x] for x in g]
        gs.append({"cids": g, "util": round(infl(gd) / CAP, 4), "cross": c})
    return {"board": name, "parts": len(groups), "need_split": True,
            "groups": gs, "util": round(ratio, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-parts", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    fs = sorted(f for f in os.listdir(a.models)
                if f.endswith(".json") and not f.startswith("_"))
    out("%-14s %3s %7s %5s  %s"
        % ("board", "IC", "膨胀%", "parts", "分组"))
    summary = []
    for f in fs:
        r, ics, by, nets = load_board(os.path.join(a.models, f))
        name = r.get("name") or f[:-5]
        wt = build_weight(ics, nets)
        rec = plan_board(name, ics, nets, wt, a.max_parts)
        rec["uuid"] = r.get("uuid")
        det = " | ".join("g%d:%d片%.0f%%跨%d"
                         % (i, len(g["cids"]), g["util"] * 100, g["cross"])
                         for i, g in enumerate(rec["groups"]))
        flag = "" if rec["parts"] == 1 else ("  超限!" if any(
            g["cross"] > CONN_SIG for g in rec["groups"]) else "")
        out("%-14s %3d %6.1f%% %5d  %s%s"
            % (name, len(ics), rec["util"] * 100, rec["parts"], det, flag))
        summary.append(rec)
        json.dump(rec, open(os.path.join(a.out, name + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        sys.stdout.flush()

    ns = sum(1 for x in summary if x["parts"] == 1)
    tp = sum(x["parts"] for x in summary)
    over = [x["board"] for x in summary
            if any(g["cross"] > CONN_SIG for g in x["groups"])]
    out("")
    out("31 块原板 -> %d 块新板（%d 块不需拆，%d 块需拆）"
        % (tp, ns, len(summary) - ns))
    if over:
        out("!! 跨网超 54 脚的板: %s" % ",".join(over))
    json.dump(summary, open(os.path.join(a.out, "_plan_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % a.out)


if __name__ == "__main__":
    main()
