#!/usr/bin/env python3
"""组级重规划：把一组原板的所有 IC 视为一个池，重新切成 N 张新板。

与逐块拆分的本质区别（这是用户要求的正确做法）：
  错误做法：B04-1 拆成 2 张、B04-2 拆成 2 张 …… 一共 10 张，板间连接被原板边界割裂。
  正确做法：B04 组 6 张板的 161 片 IC 全部合并成一个池，
            按**全组的连接关系**重新切成 N 张，跨板连接最少。

算法（为 161 片 IC 优化）：
  1. 建 IC-IC 加权图（共网数，排除电源网）
  2. 贪心多路增长：每个分区从最高度数种子开始，
     优先吸收"与该分区连接最强"的相邻芯片，同时约束面积上限
  3. 局部精修：单点移动 / 两点交换，用**增量**方式算跨网数
     （只重算与移动芯片相关的网络，O(度) 而不是 O(全网)）
  4. 多起点取最优

目标函数（用户要求：强相关器件同板，避免大量跨板走线）：
    跨板网络数  <<  面积不均衡  <<  单板超容量
  优先最小化跨板**网络数**（不是权重），因为每块板只有 54 个信号脚。

用法：
  python -I reconcile/repartition_group.py --models .work/models_all \
         --group B04 --parts 8 --out .work/repart/B04
  python -I reconcile/repartition_group.py --all --out .work/repart
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import sys

PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
CONN_SIG = 54
USABLE_W = 3937.0 - 2 * 25 - 215
USABLE_H = 3228.35 - 2 * 25
CAP = USABLE_W * USABLE_H
GAP = 20.0
# 各组目标张数与目标利用率
PLAN = {
    "B04": 8, "B05": 3, "B06": 8, "B07": 3,
    "B08": 8, "B09": 8, "B10": 3,
}
# 单块板允许的最大利用率（超过则判定该分区不可行）
MAX_UTIL = 0.78


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


class Pool:
    def __init__(self, model_dir, prefix):
        self.prefix = prefix
        self.boards = []
        self.cids = []
        self.body = []
        self.tag = []
        self.area = []
        self.src = []
        idx = {}
        for f in sorted(os.listdir(model_dir)):
            if not (f.startswith(prefix) and f.endswith(".json")):
                continue
            r = json.load(open(os.path.join(model_dir, f), encoding="utf-8"))
            bname = r.get("name") or f[:-5]
            self.boards.append(bname)
            local = {}
            for d in r["devs"]:
                if d["npin"] < 14 or d["npin"] == 64:
                    continue
                local[d["cid"]] = len(self.cids)
                idx[d["cid"]] = len(self.cids)
                self.cids.append(d["cid"])
                self.body.append((d["body_w"], d["body_h"]))
                self.tag.append(d["tag"])
                self.area.append((d["body_w"] + GAP) * (d["body_h"] + GAP))
                self.src.append(bname)
            for nm, mem in r["nets"].items():
                if is_pwr(nm):
                    continue
                m = 0
                for c, p in mem:
                    if c in local:
                        m |= 1 << idx[c]
                if bin(m).count("1") >= 2:
                    self.nets.append((nm, m)) if hasattr(self, "nets") else None
        self.n = len(self.cids)
        self.full = (1 << self.n) - 1


def load_pool(model_dir, prefix):
    """构造池；网表按全局索引重新编码。"""
    boards = []
    cids, body, tag, area, src = [], [], [], [], []
    idx = {}
    raw_nets = []
    for f in sorted(os.listdir(model_dir)):
        if not (f.startswith(prefix) and f.endswith(".json")):
            continue
        r = json.load(open(os.path.join(model_dir, f), encoding="utf-8"))
        bname = r.get("name") or f[:-5]
        boards.append(bname)
        local = {}
        for d in r["devs"]:
            if d["npin"] < 14 or d["npin"] == 64:
                continue
            g = len(cids)
            local[d["cid"]] = g
            idx[d["cid"]] = g
            cids.append(d["cid"])
            body.append((d["body_w"], d["body_h"]))
            tag.append(d["tag"])
            area.append((d["body_w"] + GAP) * (d["body_h"] + GAP))
            src.append(bname)
        for nm, mem in r["nets"].items():
            if is_pwr(nm):
                continue
            members = [local[c] for c, p in mem if c in local]
            if len(members) >= 2:
                raw_nets.append((nm, members))

    p = Pool.__new__(Pool)
    p.prefix = prefix
    p.boards = boards
    p.cids, p.body, p.tag, p.area, p.src = cids, body, tag, area, src
    p.n = len(cids)
    p.full = (1 << p.n) - 1
    p.nets = [(nm, members) for nm, members in raw_nets]
    # 索引：芯片 -> 它参与的网络
    p.net_of = [[] for _ in range(p.n)]
    for ni, (nm, members) in enumerate(p.nets):
        for m in members:
            p.net_of[m].append(ni)
    # 邻接权重
    p.adj = [collections.Counter() for _ in range(p.n)]
    for nm, members in p.nets:
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                p.adj[a][b] += 1
                p.adj[b][a] += 1
    return p


def cross_nets(p, owner, k):
    """跨板网络数（增量友好版：直接遍历 nets）。"""
    c = 0
    for nm, members in p.nets:
        first = owner[members[0]]
        for m in members[1:]:
            if owner[m] != first:
                c += 1
                break
    return c


def part_areas(p, owner, k):
    a = [0.0] * k
    for i in range(p.n):
        a[owner[i]] += p.area[i]
    return a


def pack_h(p, members):
    ds = [p.body[i] for i in members]
    cur_w = cur_h = rowh = 0.0
    for w, h in sorted(ds, key=lambda z: -z[0]):
        if cur_w + w + (GAP if cur_w else 0) > USABLE_W:
            cur_h += rowh + GAP
            cur_w, rowh = w, h
        else:
            cur_w += w + (GAP if cur_w else 0)
            rowh = max(rowh, h)
    return cur_h + rowh


def score(p, owner, k, max_util=MAX_UTIL):
    c = cross_nets(p, owner, k)
    ars = part_areas(p, owner, k)
    pen = 0.0
    for a in ars:
        r = a / CAP
        if r > max_util:
            pen += (r - max_util) * 8000
    # 每块板还要按行排布能装下
    by = collections.defaultdict(list)
    for i in range(p.n):
        by[owner[i]].append(i)
    for pi, mem in by.items():
        if not mem:
            return (1e9, 1e9, ars)
        ph = pack_h(p, mem)
        if ph > USABLE_H:
            pen += (ph / USABLE_H - 1.0) * 500
    mn, mx = min(ars), max(ars)
    bal = (mx - mn) / max(mx, 1.0)
    return (c + pen + bal * 60, c, ars)


def delta_cross(p, owner, i, newp):
    """把 i 从当前分区移到 newp，跨网数的变化量。"""
    old = owner[i]
    if old == newp:
        return 0
    # 只需要重算 i 参与的网络
    before = after = 0
    for ni in p.net_of[i]:
        nm, members = p.nets[ni]
        # 移动前是否跨
        first = owner[members[0]]
        is_cross = any(owner[m] != first for m in members[1:])
        if is_cross:
            before += 1
        # 模拟移动
        owner[i] = newp
        first2 = owner[members[0]]
        is_cross2 = any(owner[m] != first2 for m in members[1:])
        owner[i] = old
        if is_cross2:
            after += 1
    return after - before


def greedy_grow(p, k, rnd, target_util=0.55):
    """贪心多路增长：每轮给最空的分区吸收连接最强的芯片。"""
    deg = [len(p.adj[i]) for i in range(p.n)]
    owner = [-1] * p.n
    areas = [0.0] * k
    # 种子：最高度数、彼此分散
    seeds = []
    order = sorted(range(p.n), key=lambda i: -deg[i])
    for cand in order:
        if len(seeds) >= k:
            break
        if all(owner[cand] != owner[s] or True for s in seeds):
            if cand not in seeds:
                seeds.append(cand)
    for pi, s in enumerate(seeds[:k]):
        owner[s] = pi
        areas[pi] += p.area[s]
    # 填充
    remaining = [i for i in range(p.n) if owner[i] < 0]
    for _ in range(len(remaining) + 5):
        left = [i for i in range(p.n) if owner[i] < 0]
        if not left:
            break
        # 每轮给"最空"分区挑一个
        pi = min(range(k), key=lambda x: areas[x])
        best, bs = None, None
        for i in left:
            s = sum(p.adj[i][j] for j in range(p.n) if owner[j] == pi)
            slack = 1.0
            key = (-s, p.area[i] * slack)
            if bs is None or key < bs:
                bs, best = key, i
        if best is None:
            best = left[0]
        owner[best] = pi
        areas[pi] += p.area[best]
    return owner


def refine(p, owner, k, rnd, iters=4000):
    cur = list(owner)
    cs = score(p, cur, k)[0]
    n = p.n
    for _ in range(iters):
        i = rnd.randrange(n)
        a = cur[i]
        b = rnd.randrange(k)
        if a == b:
            continue
        dc = delta_cross(p, cur, i, b)
        # 面积变化评估（粗）
        ai = p.area[i]
        ars = part_areas(p, cur, k)
        na, nb = ars[a] - ai, ars[b] + ai
        pen_old = max(0.0, ars[a] / CAP - MAX_UTIL) + max(0.0, ars[b] / CAP - MAX_UTIL)
        pen_new = max(0.0, na / CAP - MAX_UTIL) + max(0.0, nb / CAP - MAX_UTIL)
        d_pen = (pen_new - pen_old) * 8000
        if dc + d_pen <= 0 or rnd.random() < 0.002:
            cur[i] = b
            cs = score(p, cur, k)[0]
    return cur


def repartition(p, k, seeds=6, iters=6000):
    best = None
    for s in range(seeds):
        rnd = random.Random(1000 + s * 37 + k)
        owner = greedy_grow(p, k, rnd)
        owner = refine(p, owner, k, rnd, iters)
        sc = score(p, owner, k)
        if best is None or sc[0] < best[0][0]:
            best = (sc, list(owner))
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=".work/models_all")
    ap.add_argument("--group")
    ap.add_argument("--parts", type=int)
    ap.add_argument("--out", required=True)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--iters", type=int, default=6000)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    targets = []
    if a.all:
        targets = sorted(PLAN.items())
    else:
        targets = [(a.group, a.parts or PLAN.get(a.group, 2))]

    summary = []
    for grp, k in targets:
        p = load_pool(a.models, grp)
        tot = sum(p.area)
        out("")
        out("=" * 92)
        out("组 %s: %d 张原板 (%s)" % (grp, len(p.boards), ",".join(p.boards)))
        out("  %d 片 IC, 膨胀面积 %.0f = %.0f%% 单板" % (p.n, tot, 100 * tot / CAP))
        out("  目标 %d 张 -> 平均利用率 %.0f%% (上限 %.0f%%)"
            % (k, 100 * tot / (CAP * k), MAX_UTIL * 100))
        out("=" * 92)

        r = repartition(p, k, a.seeds, a.iters)
        sc, owner = r
        c, _cc, ars = sc

        # 用真实划分重新算跨网与利用率
        owner2 = owner
        real_cross = cross_nets(p, owner2, k)
        real_ars = part_areas(p, owner2, k)

        by = collections.defaultdict(list)
        for i in range(p.n):
            by[owner2[i]].append(i)

        groups = []
        for pi in range(k):
            mem = by.get(pi, [])
            if not mem:
                out("  !! 板%d 为空" % (pi + 1))
                continue
            cnt = 0
            for nm, members in p.nets:
                owners = {owner2[m] for m in members}
                if len(owners) > 1 and pi in owners:
                    cnt += 1
            groups.append({
                "idx": mem,
                "des": [p.cids[i] for i in mem],
                "tags": [p.tag[i] for i in mem],
                "src": [p.src[i] for i in mem],
                "util": round(real_ars[pi] / CAP, 4),
                "cross": cnt,
                "pack_h": round(pack_h(p, mem), 1),
            })
            srcc = collections.Counter(p.src[i] for i in mem)
            out("  板%d: %2d 片  util %5.1f%%  跨网 %2d  行排高 %.0f/%.0f  来源 %s"
                % (pi + 1, len(mem), 100 * real_ars[pi] / CAP, cnt,
                   pack_h(p, mem), USABLE_H,
                   ",".join("%s x%d" % (x, y) for x, y in srcc.items())))

        over = [g for g in groups if g["cross"] > CONN_SIG]
        if over:
            out("  !! 跨网超 %d 的板: %d 张" % (CONN_SIG, len(over)))

        rec = {"group": grp, "orig_boards": p.boards, "parts": len(groups),
               "target_parts": k, "cross_max": max(g["cross"] for g in groups),
               "groups": groups}
        summary.append(rec)
        json.dump(rec, open(os.path.join(a.out, grp + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        sys.stdout.flush()

    out("")
    out("=" * 92)
    tot_b = sum(r["parts"] for r in summary)
    tot_o = sum(len(r["orig_boards"]) for r in summary)
    out("合计: 原 %d 张 -> 新 %d 张" % (tot_o, tot_b))
    for r in summary:
        out("  %-4s %2d -> %2d   最大跨网 %2d   利用率 %s"
            % (r["group"], len(r["orig_boards"]), r["parts"],
               r["cross_max"],
               " ".join("%.0f%%" % (g["util"] * 100) for g in r["groups"])))
    json.dump(summary, open(os.path.join(a.out, "_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % a.out)


if __name__ == "__main__":
    main()
