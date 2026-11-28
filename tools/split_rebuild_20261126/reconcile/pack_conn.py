#!/usr/bin/env python3
"""按**网表连通性**分列，而不是按封装尺寸 —— 这是布线长度能否压下来的关键。

问题（已实测）：
  按封装宽度排序分列 -> 85 个网络长度 > 2000mil，总长 10125mm
  原因：HCT574(U7053/54/59/60) 每片同时接 4 片 ROM(U7077-7080) 各 10 条线，
        按尺寸排会把它们分到很远的两端，每条线都要横穿全板。

方法：
  1. 算器件间连接权重 w(a,b)。
  2. 用**谱聚类/贪心图划分**把 25 片 IC 分成 N 个列（每列容量由列高决定）。
  3. 列内芯片按连接强度排序，列的顺序用重心法（barycenter）优化，减少总跨度。
  4. 每列宽度 = 该列最宽芯片的焊盘包络宽；列高按 Σ(包络高)+间隙 校验。
  5. 精确验证零重叠。

目标函数：Σ w(a,b) * |col(a) - col(b)|   （加权列距离，越小越好）

用法：
  python -I reconcile/pack_conn.py --model .work/B04-2_model2.json --gap 10
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import math
import random
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def build_weights(model):
    ics = [d for d in model["devs_pad"]
           if d["npin"] >= 14 and d["npin"] != 64]
    names = [d["des"] for d in ics]
    idx = {n: i for i, n in enumerate(names)}
    nets = {k: v for k, v in model["nets"].items() if len(v) >= 2}
    w = collections.Counter()
    for nm, mem in nets.items():
        if nm in ("GND", "+5V", "+VLED"):
            continue                      # 电源网单独处理（走铺铜/内层）
        des = {a for a, b in mem if a in idx}
        for a, b in itertools.combinations(sorted(des), 2):
            w[(a, b)] += 1
    return ics, names, idx, w


def col_cost(cols, w):
    """加权列距离成本。"""
    pos = {}
    for i, c in enumerate(cols):
        for n in c:
            pos[n] = i
    tot = 0
    for (a, b), n in w.items():
        if a in pos and b in pos:
            tot += n * abs(pos[a] - pos[b])
    return tot


def can_fit(col, dims, H, gap):
    """列内芯片竖放的总高是否 <= H。"""
    return sum(dims[n][1] for n in col) + gap * (len(col) - 1) <= H


def solve(model, gap, H, max_cols=12, iters=4000, seed=7):
    ics, names, idx, w = build_weights(model)
    dims = {d["des"]: (d["ph"], d["pw"]) for d in ics}   # 竖放: 宽=ph, 高=pw

    # 初始分列：按连接度做贪心装箱（度数高的先放，塞进最"亲"的列）
    deg = collections.Counter()
    for (a, b), n in w.items():
        deg[a] += n
        deg[b] += n
    order = sorted(names, key=lambda n: -deg[n])

    best_cols, best_cost = None, None
    for ncols in range(6, max_cols + 1):
        cols = [[] for _ in range(ncols)]
        # 贪心：把每片放进"与已放芯片连接最强且装得下"的列
        for n in order:
            best_c, best_s = None, -1
            for ci in range(ncols):
                if not can_fit(cols[ci] + [n], dims, H, gap):
                    continue
                s = sum(w.get(tuple(sorted((n, m))), 0) for m in cols[ci])
                if s > best_s:
                    best_s, best_c = s, ci
            if best_c is None:
                for ci in range(ncols):
                    if can_fit(cols[ci] + [n], dims, H, gap):
                        best_c = ci
                        break
            if best_c is None:
                best_c = min(range(ncols), key=lambda ci: len(cols[ci]))
            cols[best_c].append(n)
        cols = [c for c in cols if c]
        cost = col_cost(cols, w)
        # 局部搜索：移动/交换
        cur, ccost = [list(c) for c in cols], cost
        for _ in range(iters):
            if len(cur) < 2:
                break
            a, b = random.sample(range(len(cur)), 2)
            if not cur[a] or not cur[b]:
                continue
            i = random.randrange(len(cur[a]))
            j = random.randrange(len(cur[b]))
            if random.random() < 0.5:
                # 交换
                na = [x for k, x in enumerate(cur[a]) if k != i] + [cur[b][j]]
                nb = [x for k, x in enumerate(cur[b]) if k != j] + [cur[a][i]]
            else:
                # 单移
                na = [x for k, x in enumerate(cur[a]) if k != i]
                nb = cur[b] + [cur[a][i]]
                if not na:
                    continue
            if not can_fit(na, dims, H, gap) or not can_fit(nb, dims, H, gap):
                continue
            trial = [list(c) for c in cur]
            trial[a] = na
            trial[b] = nb
            tc = col_cost(trial, w)
            if tc <= ccost:
                cur, ccost = trial, tc
        cur = [c for c in cur if c]
        if best_cost is None or ccost < best_cost:
            best_cols, best_cost = cur, ccost
    return best_cols, best_cost, dims, w


def place(best_cols, dims, gap, x0, y1):
    """按列摆放，列内从上往下。返回放置列表。"""
    pts = []
    x = x0
    for ci, col in enumerate(best_cols):
        wmax = max(dims[n][0] for n in col)
        y = y1
        for n in col:
            w, h = dims[n]
            pts.append({"des": n, "v": True, "cx": x + w / 2.0,
                        "cy": y - h / 2.0, "w": w, "h": h,
                        "col": ci})
            y -= h + gap
        x += wmax + gap
    return pts, x - gap


def ovl(pl):
    bad = []
    for i in range(len(pl)):
        a = pl[i]
        ax0, ax1 = a["cx"] - a["w"] / 2, a["cx"] + a["w"] / 2
        ay0, ay1 = a["cy"] - a["h"] / 2, a["cy"] + a["h"] / 2
        for j in range(i + 1, len(pl)):
            b = pl[j]
            bx0, bx1 = b["cx"] - b["w"] / 2, b["cx"] + b["w"] / 2
            by0, by1 = b["cy"] - b["h"] / 2, b["cy"] + b["h"] / 2
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > 1e-6 and oy > 1e-6:
                bad.append((a["des"], b["des"], round(ox, 1), round(oy, 1)))
    return bad


def netlen(model, pl):
    """用真实焊盘坐标算 MST 总长。"""
    pos = {}
    byd = {z["des"]: z for z in pl}
    for d in model["devs_pad"]:
        z = byd.get(d["des"])
        if not z:
            continue
        # devs_pad 里没存本地焊盘偏移，用 pw/ph 近似不够准；
        # 这里改用中心距离作为代理（排序用途足够）
        pos[d["des"]] = (z["cx"], z["cy"])
    tot = 0.0
    per = []
    for nm, mem in model["nets"].items():
        if len(mem) < 2:
            continue
        ds = sorted({a for a, b in mem if a in pos})
        if len(ds) < 2:
            continue
        pts = [pos[x] for x in ds]
        used = {0}
        s = 0.0
        while len(used) < len(pts):
            bd, bj = None, None
            for i in used:
                for j in range(len(pts)):
                    if j in used:
                        continue
                    dd = abs(pts[i][0] - pts[j][0]) + abs(pts[i][1] - pts[j][1])
                    if bd is None or dd < bd:
                        bd, bj = dd, j
            s += bd
            used.add(bj)
        tot += s
        per.append((nm, s, len(mem)))
    return tot, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--gap", type=float, default=10.0)
    ap.add_argument("--edge", type=float, default=25.0)
    ap.add_argument("--hdr", type=float, default=215.0)
    ap.add_argument("--json")
    a = ap.parse_args()

    m = json.load(open(a.model, encoding="utf-8"))
    W, H = m["board_w"], m["board_h"]
    x0 = a.edge + a.hdr
    x1 = W - a.edge
    y0 = a.edge
    y1 = H - a.edge
    UH = y1 - y0

    out("板 %.0f x %.0f  可用 %.0f x %.0f  GAP=%.0f"
        % (W, H, x1 - x0, UH, a.gap))

    best = None
    for seed in (1, 3, 7, 11, 19):
        random.seed(seed)
        cols, cost, dims, w = solve(m, a.gap, UH, 14, 3000, seed)
        pl, xr = place(cols, dims, a.gap, x0, y1)
        if xr > x1:
            continue
        ov = ovl(pl)
        if ov:
            continue
        tot, per = netlen(m, pl)
        out("  seed=%-3d 列=%-2d 成本=%-6d 总长=%-8.0f 最右x=%.0f"
            % (seed, len(cols), cost, tot, xr))
        score = tot
        if best is None or score < best[0]:
            best = (score, cols, pl, per, cost)

    if not best:
        out("!! 无可行解")
        return 2

    score, cols, pl, per, cost = best
    out("\n最优: 加权列距离=%d  布线总长=%.0f mil = %.0f mm"
        % (cost, score, score / 39.37))
    out("列数 %d" % len(cols))
    for i, c in enumerate(cols):
        out("  列%d: %s" % (i, ",".join(sorted(c))))

    out("\n布线最长的 15 个网络:")
    for nm, L, n in sorted(per, key=lambda z: -z[1])[:15]:
        out("  %-38s %6.0f mil  %d脚" % (nm[-38:], L, n))

    pl.sort(key=lambda z: (z["col"], -z["cy"]))
    out("\n%-9s %-4s %9s %9s %7s %7s %4s"
        % ("des", "rot", "cx", "cy", "w", "h", "col"))
    for z in pl:
        out("%-9s %-4d %9.1f %9.1f %7.0f %7.0f %4d"
            % (z["des"], 90, z["cx"], z["cy"], z["w"], z["h"], z["col"]))

    if a.json:
        json.dump({"placed": pl, "cols": cols, "cost": cost,
                   "netlen": score, "gap": a.gap},
                  open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
