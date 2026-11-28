#!/usr/bin/env python3
"""验证并优化 B04-2 的 8 列混装方案（按连通性）。

关键几何（实测，竖放 rot=90）：
  U7077-7080 (28脚): 宽 685.1, 高 1370.9   每列最多 2 片
  U7049/52/53/54/59/60 (20脚): 宽 384.5, 高 957.6   每列 3 片
  U7085-7088 (16脚 283): 宽 363.0, 高 763.0   每列 4 片
  U7051/55/56/57/58/61/62/63/64/67 (16脚 157): 宽 352.8, 高 763.0  每列 4 片
  U7186 (14脚 86): 宽 363.0, 高 663.0

可用区: 宽 3672 (排针215 + 两边25), 高 3178

用连通性做列分配 + 列内排序 + 列顺序优化。
"""
from __future__ import annotations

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


MODEL = ".work/B04-2_model2.json"
H = 3178.0
GAP = 10.0
EDGE = 25.0
HDR = 215.0

m = json.load(open(MODEL, encoding="utf-8"))
ics = [d for d in m["devs_pad"] if d["npin"] >= 14 and d["npin"] != 64]
names = [d["des"] for d in ics]
W_board = m["board_w"]

# 竖放尺寸: (宽, 高)
dims = {d["des"]: (d["ph"], d["pw"]) for d in ics}

# 连接权重（排除电源网）
idx = set(names)
wt = collections.Counter()
for nm, mem in m["nets"].items():
    if nm in ("GND", "+5V", "+VLED"):
        continue
    ds = {a for a, b in mem if a in idx}
    for a, b in itertools.combinations(sorted(ds), 2):
        wt[(a, b)] += 1


def wof(a, b):
    return wt.get(tuple(sorted((a, b))), 0)


def col_h(col):
    return sum(dims[n][1] for n in col) + GAP * (len(col) - 1)


def col_w(col):
    return max(dims[n][0] for n in col)


def cost(cols):
    pos = {}
    for i, c in enumerate(cols):
        for n in c:
            pos[n] = i
    return sum(v * abs(pos[a] - pos[b]) for (a, b), v in wt.items()
               if a in pos and b in pos)


# ---------- 构造：8 列，允许混装 ----------
def build_cols():
    """按宽度分档做种子，再用连通性做局部搜索。"""
    seeds = []
    # 种子：按宽度从大到小，装满一列再开下一列（高度优先）
    order = sorted(names, key=lambda n: (-dims[n][0], -dims[n][1]))
    best = None
    for trial in range(200):
        random.seed(trial)
        cols = []
        pool = list(order)
        # 大件先独立成列
        for n in sorted(pool, key=lambda z: (-dims[z][0], -dims[z][1])):
            placed = False
            for c in cols:
                # 只有当该件宽度 <= 列宽（列宽由最宽件决定）才能混装
                if dims[n][0] <= col_w(c) + 1e-6 and col_h(c + [n]) <= H + 1e-6:
                    c.append(n)
                    placed = True
                    break
            if not placed:
                cols.append([n])
        # 局部搜索：最小化连通成本
        cur = [list(c) for c in cols]
        cc = cost(cur)
        for _ in range(3000):
            if len(cur) < 2:
                break
            a, b = random.sample(range(len(cur)), 2)
            if not cur[a] or not cur[b]:
                continue
            i = random.randrange(len(cur[a]))
            j = random.randrange(len(cur[b]))
            if random.random() < 0.5:
                na = [x for k, x in enumerate(cur[a]) if k != i] + [cur[b][j]]
                nb = [x for k, x in enumerate(cur[b]) if k != j] + [cur[a][i]]
            else:
                na = [x for k, x in enumerate(cur[a]) if k != i]
                nb = cur[b] + [cur[a][i]]
                if not na:
                    continue
            if col_h(na) > H + 1e-6 or col_h(nb) > H + 1e-6:
                continue
            t = [list(c) for c in cur]
            t[a] = na
            t[b] = nb
            tc = cost(t)
            if tc <= cc:
                cur, cc = t, tc
        cur = [c for c in cur if c]
        tw = sum(col_w(c) for c in cur) + GAP * (len(cur) - 1)
        if tw > W_board - EDGE * 2 - HDR:
            continue
        if best is None or cc < best[0]:
            best = (cc, [list(c) for c in cur])
    return best


best = build_cols()
if not best:
    out("!! 无可行分列")
    sys.exit(2)

cc, cols = best
out("列数 %d  加权列距离 %d" % (len(cols), cc))
tw = 0
for i, c in enumerate(cols):
    w = col_w(c)
    tw += w
    out("  列%-2d 宽%6.1f 高%7.1f/%0.f  %d片  %s"
        % (i, w, col_h(c), H, len(c), ",".join(sorted(c))))
tw += GAP * (len(cols) - 1)
out("总宽 %.1f (+排针%.0f +边%.0f) = %.1f / 板宽 %.0f"
    % (tw, HDR, EDGE * 2, tw + HDR + EDGE * 2, W_board))

# ---------- 列排序：重心法 ----------
def bary(cols):
    pos = {}
    for i, c in enumerate(cols):
        for n in c:
            pos[n] = i
    nb = {n: [] for n in names}
    for (a, b), v in wt.items():
        if a in nb and b in nb:
            for _ in range(min(v, 5)):
                nb[a].append(b)
                nb[b].append(a)
    score = {}
    for i, c in enumerate(cols):
        s = 0.0
        cnt = 0
        for n in c:
            for o in nb[n]:
                s += pos[o]
                cnt += 1
        score[i] = s / cnt if cnt else i
    order = sorted(range(len(cols)), key=lambda i: score[i])
    return [cols[i] for i in order]


prev = None
for _ in range(20):
    cols = bary(cols)
    c2 = cost(cols)
    if prev is not None and c2 >= prev:
        break
    prev = c2
out("\n重心排序后 成本 %d" % cost(cols))

# ---------- 出坐标 ----------
x = EDGE + HDR
y1 = H - EDGE
placed = []
for i, c in enumerate(cols):
    c2 = sorted(c, key=lambda n: -sum(wof(n, o) for o in c))
    y = y1
    for n in c2:
        w, h = dims[n]
        placed.append({"des": n, "v": True,
                       "cx": x + w / 2.0, "cy": y - h / 2.0,
                       "w": w, "h": h, "col": i})
        y -= h + GAP
    x += col_w(c) + GAP

# ---------- 零重叠验证 ----------
bad = []
for i in range(len(placed)):
    a = placed[i]
    ax0, ax1 = a["cx"] - a["w"] / 2, a["cx"] + a["w"] / 2
    ay0, ay1 = a["cy"] - a["h"] / 2, a["cy"] + a["h"] / 2
    for j in range(i + 1, len(placed)):
        b = placed[j]
        bx0, bx1 = b["cx"] - b["w"] / 2, b["cx"] + b["w"] / 2
        by0, by1 = b["cy"] - b["h"] / 2, b["cy"] + b["h"] / 2
        ox = min(ax1, bx1) - max(ax0, bx0)
        oy = min(ay1, by1) - max(ay0, by0)
        if ox > 1e-6 and oy > 1e-6:
            bad.append((a["des"], b["des"], round(ox, 1), round(oy, 1)))

out("\n=== 零重叠验证 ===")
out("重叠对数: %d" % len(bad))
for z in bad[:10]:
    out("  %s <-> %s  x过%.1f y过%.1f" % z)

xmax = max(p["cx"] + p["w"] / 2 for p in placed)
xmin = min(p["cx"] - p["w"] / 2 for p in placed)
ymax = max(p["cy"] + p["h"] / 2 for p in placed)
ymin = min(p["cy"] - p["h"] / 2 for p in placed)
out("占用 x[%.1f, %.1f] y[%.1f, %.1f]   板 x[0,%.0f] y[0,%.0f]"
    % (xmin, xmax, ymin, ymax, W_board, H_board := m["board_h"]))
out("全部在板内: %s" % (xmin >= EDGE - 1e-6 and xmax <= W_board - EDGE + 1e-6
                      and ymin >= EDGE - 1e-6 and ymax <= H_board - EDGE + 1e-6))

if not bad:
    json.dump({"placed": placed, "cols": cols, "gap": GAP,
               "cost": cost(cols)},
              open(".work/B04-2_pack_final.json", "w", encoding="utf-8",
                   newline="\n"), ensure_ascii=False, indent=1)
    out("\n-> .work/B04-2_pack_final.json")
