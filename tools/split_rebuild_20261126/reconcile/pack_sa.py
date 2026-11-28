#!/usr/bin/env python3
"""B04-2 精确装箱：允许每片 IC 独立选择横放/竖放，用模拟退火找零重叠解。

为什么需要这个：
  纯竖放最少 9 列，宽度 4003 > 可用 3672 —— 差 331mil，无解。
  但 4 片 ROM 横放时只占 1370.9 x 685.1，
  "2片一行 x 2行" 只占 2751.7 宽 x 1380.2 高，比竖放省 421mil 宽度。
  所以必须允许**逐片独立选择朝向**，不能用统一朝向。

目标（优先级）：
  1. 零重叠（硬约束）
  2. 全部在板框内（硬约束）
  3. 加权连接距离最小（决定布线难度）
  4. 器件间留出尽量大的通道（决定能否走线）

方法：
  * 模拟退火：状态 = 每片的 (x, y, 朝向)
  * 每步：随机选一片，随机平移或翻转朝向
  * 能量 = 重叠惩罚 + 越界惩罚 + Σw(a,b)*距离 + 通道惩罚
  * 温度从高到低，接受概率 exp(-ΔE/T)
  * 最后从最优解出发做一次"压实"（往左/下推）

用法：
  python -I reconcile/pack_sa.py --model .work/B04-2_model2.json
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


class Problem:
    def __init__(self, model, gap, edge, hdr):
        self.m = model
        ics = [d for d in model["devs_pad"]
               if d["npin"] >= 14 and d["npin"] != 64]
        self.names = [d["des"] for d in ics]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.wh = {}          # des -> (横放宽, 横放高)
        for d in ics:
            self.wh[d["des"]] = (d["pw"], d["ph"])

        W = model["board_w"]
        H = model["board_h"]
        self.x0 = edge + hdr
        self.x1 = W - edge
        self.y0 = edge
        self.y1 = H - edge
        self.gap = gap
        self.edge = edge

        # 连接权重（排除电源网）
        self.wt = collections.Counter()
        idx = set(self.names)
        for nm, mem in model["nets"].items():
            if nm in ("GND", "+5V", "+VLED"):
                continue
            ds = {a for a, b in mem if a in idx}
            for a, b in itertools.combinations(sorted(ds), 2):
                self.wt[(a, b)] += 1
        self.pairs = list(self.wt.items())

        # 每片可用的朝向
        self.opts = {}
        for n in self.names:
            w, h = self.wh[n]
            o = [(w, h)]
            if abs(w - h) > 1e-6:
                o.append((h, w))
            self.opts[n] = o

        self.ux = self.x1 - self.x0
        self.uy = self.y1 - self.y0

    def sizes(self, st):
        """st: {des: (orient, cx, cy)}"""
        r = {}
        for n, (oi, cx, cy) in st.items():
            w, h = self.opts[n][oi]
            r[n] = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        return r

    def energy(self, st, detail=False):
        bx = self.sizes(st)
        ov = 0.0
        n_ov = 0
        ns = self.names
        for i in range(len(ns)):
            a = bx[ns[i]]
            for j in range(i + 1, len(ns)):
                b = bx[ns[j]]
                ox = min(a[2], b[2]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[1], b[1])
                if ox > 0 and oy > 0:
                    ov += ox * oy
                    n_ov += 1
        e = ov * 8.0

        # 越界
        outb = 0.0
        for a in bx.values():
            outb += max(0, self.x0 - a[0]) + max(0, a[2] - self.x1)
            outb += max(0, self.y0 - a[1]) + max(0, a[3] - self.y1)
        e += outb * 8.0

        # 连接距离（曼哈顿，中心到中心）
        for (a, b), w in self.pairs:
            ca = st[a]
            cb = st[b]
            e += 0.02 * w * (abs(ca[1] - cb[1]) + abs(ca[2] - cb[2]))

        # 通道奖励：鼓励器件之间留 ≥gap
        if n_ov == 0:
            for i in range(len(ns)):
                a = bx[ns[i]]
                for j in range(i + 1, len(ns)):
                    b = bx[ns[j]]
                    gx = max(b[0] - a[2], a[0] - b[2])
                    gy = max(b[1] - a[3], a[1] - b[3])
                    g = max(gx, gy)
                    if 0 <= g < self.gap:
                        e += (self.gap - g) * 0.5
        if detail:
            return e, n_ov, outb
        return e


def anneal(P, iters=200000, seed=1):
    rnd = random.Random(seed)
    # 初始：按宽度从大到小逐行摆放
    st = {}
    x = P.x0
    y = P.y1
    rowh = 0.0
    order = sorted(P.names, key=lambda n: -P.wh[n][0] * P.wh[n][1])
    for n in order:
        w, h = P.wh[n]
        if x + w > P.x1:
            x = P.x0
            y -= rowh + P.gap
            rowh = 0.0
        st[n] = (0, x + w / 2, y - h / 2)
        x += w + P.gap
        rowh = max(rowh, h)

    E = P.energy(st)
    best, bestE = dict(st), E
    T0, T1 = 800.0, 0.02
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / iters)
        n = rnd.choice(P.names)
        oi, cx, cy = st[n]
        r = rnd.random()
        if r < 0.15:
            new = (1 - oi, cx, cy)
        elif r < 0.55:
            new = (oi, cx + rnd.gauss(0, 40), cy + rnd.gauss(0, 40))
        else:
            new = (oi, P.x0 + rnd.random() * P.ux, P.y0 + rnd.random() * P.uy)
        old = st[n]
        st[n] = new
        E2 = P.energy(st)
        if E2 < E or rnd.random() < math.exp(-(E2 - E) / max(T, 1e-9)):
            E = E2
            if E < bestE:
                bestE, best = E, dict(st)
        else:
            st[n] = old
    return best, bestE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--gap", type=float, default=25.0)
    ap.add_argument("--edge", type=float, default=25.0)
    ap.add_argument("--hdr", type=float, default=215.0)
    ap.add_argument("--iters", type=int, default=200000)
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--json")
    a = ap.parse_args()

    m = json.load(open(a.model, encoding="utf-8"))
    P = Problem(m, a.gap, a.edge, a.hdr)
    out("板 %.0f x %.0f 可用 %.0f x %.0f  GAP=%.0f  %d 片"
        % (m["board_w"], m["board_h"], P.ux, P.uy, a.gap, len(P.names)))

    best = None
    for s in range(1, a.seeds + 1):
        st, E = anneal(P, a.iters, s)
        e, nov, outb = P.energy(st, detail=True)
        out("  seed=%d E=%.1f 重叠对=%d 越界=%.1f" % (s, E, nov, outb))
        if best is None or E < best[0]:
            best = (E, st)
    E, st = best
    e, nov, outb = P.energy(st, detail=True)

    # 压实：把每片尽量往左/下推
    for _ in range(6):
        for n in sorted(P.names, key=lambda z: st[z][1]):
            oi, cx, cy = st[n]
            for step in (60, 30, 15, 7, 3, 1):
                for dx, dy in ((-step, 0), (0, -step)):
                    old = st[n]
                    st[n] = (oi, cx + dx, cy + dy)
                    e2, ov2, ob2 = P.energy(st, detail=True)
                    if ov2 == 0 and ob2 == 0 and e2 <= e:
                        cx, cy = st[n][1], st[n][2]
                        e = e2
                    else:
                        st[n] = old
    e, nov, outb = P.energy(st, detail=True)

    out("\n最终: E=%.1f 重叠对=%d 越界=%.1f" % (e, nov, outb))
    bx = P.sizes(st)
    xmin = min(v[0] for v in bx.values())
    xmax = max(v[2] for v in bx.values())
    ymin = min(v[1] for v in bx.values())
    ymax = max(v[3] for v in bx.values())
    out("占用 x[%.1f,%.1f] y[%.1f,%.1f]" % (xmin, xmax, ymin, ymax))

    if nov or outb > 1e-6:
        out("!! 未取得零重叠解")
        return 2

    placed = []
    for n in P.names:
        oi, cx, cy = st[n]
        w, h = P.opts[n][oi]
        placed.append({"des": n, "rot": 0 if oi == 0 else 90,
                       "cx": cx, "cy": cy, "w": w, "h": h})
    placed.sort(key=lambda z: (-z["cy"], z["cx"]))
    out("\n%-9s %-4s %9s %9s %7s %7s"
        % ("des", "rot", "cx", "cy", "w", "h"))
    for z in placed:
        out("%-9s %-4d %9.1f %9.1f %7.0f %7.0f"
            % (z["des"], z["rot"], z["cx"], z["cy"], z["w"], z["h"]))

    # 最小通道
    gs = []
    for i in range(len(placed)):
        A = placed[i]
        ax0, ax1 = A["cx"] - A["w"] / 2, A["cx"] + A["w"] / 2
        ay0, ay1 = A["cy"] - A["h"] / 2, A["cy"] + A["h"] / 2
        for j in range(i + 1, len(placed)):
            B = placed[j]
            bx0_, bx1_ = B["cx"] - B["w"] / 2, B["cx"] + B["w"] / 2
            by0_, by1_ = B["cy"] - B["h"] / 2, B["cy"] + B["h"] / 2
            gx = max(bx0_ - ax1, ax0 - bx1_)
            gy = max(by0_ - ay1, ay0 - by1_)
            gs.append(max(gx, gy))
    out("\n最小通道 %.1f mil, 中位 %.1f" % (min(gs), sorted(gs)[len(gs) // 2]))

    if a.json:
        json.dump({"placed": placed, "gap": a.gap, "energy": e},
                  open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("-> %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
