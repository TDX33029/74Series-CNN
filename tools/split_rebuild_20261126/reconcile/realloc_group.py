#!/usr/bin/env python3
"""组级重分配：把一组原板的所有 IC 视为一个池，切成 k 张新板。

用户明确的要求（这是唯一正确方向）：
  1. **整组池化**，不是逐块拆分。B04 组的 161 片 IC 重新分配到 N 张新板。
  2. **跨板信号暴增是正常的** —— 这正是需要多分板的原因。
  3. 每张板约束：
       - 跨板网络数 <= 54  (64 脚连接器 - 2xVLED - 4xGND - 4x+5V)
       - 膨胀面积利用率 <= UTIL_MAX  （留出真实走线通道）
  4. **板数自动增加**，直到两个约束都满足。绝不做"每块原板只拆 2 张"这种事。

算法：
  多起点 FM 风格分区：
    * 种子按度数选，生长时优先吸收"连接最强 + 与原板同源"的邻居
    * 局部精修：单点移动 + 两点交换，用增量方式算跨网
    * 硬约束违反量给极大权重，跨网数次之，利用率均衡最后

用法：
  python -I reconcile/realloc_group.py --models .work/models_all --group B04
  python -I reconcile/realloc_group.py --models .work/models_all --all
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import sys

PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
CONN_SIG = 54
USABLE_W = 3937.0 - 2 * 25 - 215
USABLE_H = 3228.35 - 2 * 25
CAP = USABLE_W * USABLE_H
GAP = 20.0
UTIL_MAX = 0.55          # 单板膨胀面积上限（留走线空间）
UTIL_TARGET = 0.45       # 期望值


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


class Pool:
    pass


def load_pool(model_dir, prefix):
    p = Pool()
    p.prefix = prefix
    p.boards, p.cids, p.body, p.tag, p.area, p.src = [], [], [], [], [], []
    raw = []
    idx = {}
    for f in sorted(os.listdir(model_dir)):
        if not (f.startswith(prefix) and f.endswith(".json")):
            continue
        r = json.load(open(os.path.join(model_dir, f), encoding="utf-8"))
        bn = r.get("name") or f[:-5]
        p.boards.append(bn)
        local = {}
        for d in r["devs"]:
            if d["npin"] < 14 or d["npin"] == 64:
                continue
            g = len(p.cids)
            local[d["cid"]] = g
            idx[d["cid"]] = g
            p.cids.append(d["cid"])
            p.body.append((d["body_w"], d["body_h"]))
            p.tag.append(d["tag"])
            p.area.append((d["body_w"] + GAP) * (d["body_h"] + GAP))
            p.src.append(bn)
        for nm, mem in r["nets"].items():
            if is_pwr(nm):
                continue
            ms = [local[c] for c, _ in mem if c in local]
            if len(ms) >= 2:
                raw.append((nm, ms))
    p.n = len(p.cids)
    p.nets = raw
    # 每片 IC 参与的网络索引
    p.net_of = [[] for _ in range(p.n)]
    for ni, (nm, ms) in enumerate(p.nets):
        for m in ms:
            p.net_of[m].append(ni)
    # 邻接权重（同源加成由算法处理）
    p.adj = [collections.Counter() for _ in range(p.n)]
    for nm, ms in p.nets:
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                a, b = ms[i], ms[j]
                p.adj[a][b] += 1
                p.adj[b][a] += 1
    p.srcid = []
    seen = {}
    for s in p.src:
        if s not in seen:
            seen[s] = len(seen)
        p.srcid.append(seen[s])
    p.nsrc = len(seen)
    return p


def part_stats(p, owner, k):
    """返回 (每板跨网数列表, 每板面积列表)。跨网 = 该板与外界相连的网络数。"""
    area = [0.0] * k
    for i in range(p.n):
        area[owner[i]] += p.area[i]
    cross = [0] * k
    for nm, ms in p.nets:
        own = {owner[m] for m in ms}
        if len(own) > 1:
            for o in own:
                cross[o] += 1
    return cross, area


def part_h(p, members):
    cur_w = cur_h = rowh = 0.0
    for w, h in sorted([p.body[i] for i in members], key=lambda z: -z[0]):
        if cur_w + w + (GAP if cur_w else 0) > USABLE_W:
            cur_h += rowh + GAP
            cur_w, rowh = w, h
        else:
            cur_w += w + (GAP if cur_w else 0)
            rowh = max(rowh, h)
    return cur_h + rowh


def cost_fn(p, owner, k):
    cross, area = part_stats(p, owner, k)
    by = collections.defaultdict(list)
    for i in range(p.n):
        by[owner[i]].append(i)
    pen = 0.0
    for pi in range(k):
        mem = by.get(pi, [])
        if not mem:
            pen += 5000
            continue
        r = area[pi] / CAP
        if r > UTIL_MAX:
            pen += (r - UTIL_MAX) * 20000
        ph = part_h(p, mem)
        if ph > USABLE_H:
            pen += (ph / USABLE_H - 1.0) * 2000
    # 跨网超 54 的硬惩罚
    over = sum(max(0, c - CONN_SIG) for c in cross)
    pen += over * 3000
    # 次目标：跨网总数
    tot_cross = sum(cross) / 2.0
    # 均衡
    bal = (max(area) - min(a for a in area if a > 0)) / max(max(area), 1.0)
    return pen + tot_cross + bal * 30, cross, area


def grow(p, k, rnd, same_src_bonus=6.0):
    deg = [sum(p.adj[i].values()) for i in range(p.n)]
    owner = [-1] * p.n
    area = [0.0] * k

    # 种子：度数最高且分散
    order = sorted(range(p.n), key=lambda i: -deg[i])
    seeds = []
    for c in order:
        if len(seeds) >= k:
            break
        far = True
        for s in seeds:
            if c in p.adj[s] or s in p.adj[c]:
                far = False
                break
        if far or len(seeds) < k // 2:
            seeds.append(c)
    while len(seeds) < k:
        c = order[len(seeds) % len(order)]
        if c not in seeds:
            seeds.append(c)
        else:
            for c2 in order:
                if c2 not in seeds:
                    seeds.append(c2)
                    break
    for pi, s in enumerate(seeds[:k]):
        owner[s] = pi
        area[pi] += p.area[s]

    while any(o < 0 for o in owner):
        left = [i for i in range(p.n) if owner[i] < 0]
        pi = min(range(k), key=lambda x: area[x])
        best, bs = None, None
        for i in left:
            s = sum(p.adj[i][j] for j in range(p.n) if owner[j] == pi)
            # 同源加成：优先留在同一块原板内
            same = sum(1 for j in range(p.n)
                       if owner[j] == pi and p.srcid[j] == p.srcid[i])
            sc = -(s + same * same_src_bonus)
            key = (sc, p.area[i])
            if bs is None or key < bs:
                bs, best = key, i
        if best is None:
            break
        owner[best] = pi
        area[pi] += p.area[best]
    return owner


def dcross(p, owner, i, newp):
    old = owner[i]
    if old == newp:
        return 0
    b = a = 0
    for ni in p.net_of[i]:
        _, ms = p.nets[ni]
        first = owner[ms[0]]
        if any(owner[m] != first for m in ms[1:]):
            b += 1
        owner[i] = newp
        f2 = owner[ms[0]]
        if any(owner[m] != f2 for m in ms[1:]):
            a += 1
        owner[i] = old
    return a - b


def refine(p, owner, k, rnd, iters=8000):
    cur = list(owner)
    cur_c, _, cur_a = cost_fn(p, cur, k)
    for _ in range(iters):
        i = rnd.randrange(p.n)
        a = cur[i]
        b = rnd.randrange(k)
        if a == b:
            continue
        ai = p.area[i]
        na, nb = cur_a[a] - ai, cur_a[b] + ai
        po = max(0.0, cur_a[a] / CAP - UTIL_MAX) + max(0.0, cur_a[b] / CAP - UTIL_MAX)
        pn = max(0.0, na / CAP - UTIL_MAX) + max(0.0, nb / CAP - UTIL_MAX)
        dpen = (pn - po) * 20000
        dc = dcross(p, cur, i, b)
        if dc + dpen <= 0 or rnd.random() < 0.003:
            cur[i] = b
            cur_a[a] = na
            cur_a[b] = nb
            cur_c = cost_fn(p, cur, k)[0]
    return cur


def solve(p, k, seeds, iters):
    best = None
    for s in range(seeds):
        rnd = random.Random(777 + s * 131 + k * 17)
        o = grow(p, k, rnd)
        o = refine(p, o, k, rnd, iters)
        c, cross, area = cost_fn(p, o, k)
        if best is None or c < best[0]:
            best = (c, list(o), cross, area)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=".work/models_all")
    ap.add_argument("--group")
    ap.add_argument("--out", required=True)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--kmin", type=int, default=0)
    ap.add_argument("--kmax", type=int, default=22)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--iters", type=int, default=6000)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    groups = (sorted({f[:3] for f in os.listdir(a.models)
                      if f.endswith(".json") and not f.startswith("_")
                      and f[:3] in ("B04", "B05", "B06", "B07",
                                    "B08", "B09", "B10")})
              if a.all else [a.group])

    summary = []
    for grp in groups:
        p = load_pool(a.models, grp)
        tot = sum(p.area)
        base = tot / CAP
        # 起始 k：按目标利用率估
        k0 = a.kmin or max(2, math.ceil(tot / (CAP * UTIL_MAX)))

        out("")
        out("=" * 96)
        out("组 %s: %d 张原板   %d 片 IC   总膨胀 %.0f%% 单板"
            % (grp, len(p.boards), p.n, 100 * base))
        out("  起点 k=%d   单板上限 %.0f%%   跨网上限 %d"
            % (k0, UTIL_MAX * 100, CONN_SIG))
        out("=" * 96)

        chosen = None
        for k in range(k0, a.kmax + 1):
            c, owner, cross, area = solve(p, k, a.seeds, a.iters)
            mx_c = max(cross)
            mx_u = max(area) / CAP
            ok = (mx_c <= CONN_SIG) and (mx_u <= UTIL_MAX + 1e-9)
            out("  k=%2d  最大跨网 %3d  最大利用率 %4.1f%%  %s"
                % (k, mx_c, 100 * mx_u, "PASS" if ok else ""))
            if ok:
                chosen = (k, owner, cross, area)
                break

        if not chosen:
            out("  !! 到 k=%d 仍不满足，需继续增加" % a.kmax)
            continue

        k, owner, cross, area = chosen
        by = collections.defaultdict(list)
        for i in range(p.n):
            by[owner[i]].append(i)
        groups_out = []
        for pi in range(k):
            mem = sorted(by.get(pi, []))
            if not mem:
                continue
            srcc = collections.Counter(p.src[i] for i in mem)
            groups_out.append({
                "idx": mem,
                "des": [p.cids[i] for i in mem],
                "tags": [p.tag[i] for i in mem],
                "src": [p.src[i] for i in mem],
                "util": round(area[pi] / CAP, 4),
                "cross": cross[pi],
                "pack_h": round(part_h(p, mem), 1),
                "src_mix": dict(srcc),
            })
        out("")
        out("  选定 k=%d" % k)
        for pi, g in enumerate(groups_out):
            out("    板%-2d %2d 片  util %5.1f%%  跨网 %2d  行排高 %.0f  来源 %s"
                % (pi + 1, len(g["idx"]), g["util"] * 100, g["cross"],
                   g["pack_h"], ",".join("%s x%d" % (x, y)
                                         for x, y in g["src_mix"].items())))

        rec = {"group": grp, "orig_boards": p.boards, "parts": len(groups_out),
               "util_total": round(base, 4),
               "max_cross": max(g["cross"] for g in groups_out),
               "max_util": round(max(g["util"] for g in groups_out), 4),
               "groups": groups_out}
        summary.append(rec)
        json.dump(rec, open(os.path.join(a.out, grp + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        sys.stdout.flush()

    if summary:
        out("")
        out("=" * 96)
        out("%-6s %6s %6s %10s %10s" % ("组", "原板", "新板", "最大跨网", "最大利用率"))
        to = tn = 0
        for r in summary:
            to += len(r["orig_boards"])
            tn += r["parts"]
            out("%-6s %6d %6d %10d %9.1f%%"
                % (r["group"], len(r["orig_boards"]), r["parts"],
                   r["max_cross"], r["max_util"] * 100))
        out("%-6s %6d %6d" % ("合计", to, tn))
        json.dump(summary, open(os.path.join(a.out, "_summary.json"), "w",
                                encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("-> %s" % a.out)


if __name__ == "__main__":
    main()
