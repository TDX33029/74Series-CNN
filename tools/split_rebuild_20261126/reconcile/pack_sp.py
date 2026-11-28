#!/usr/bin/env python3
"""B04-2 IC 摆放 —— 用**芯片本体 bbox** 做硬约束（不是焊盘包络）。

为什么必须用本体 bbox：
  实测差异（rot=0 长度方向）：
    W27C512-45Z   (28脚) 本体 1468.0 vs 焊盘 1370.9   +97.1 mil
    CD74HCT574EE4 (20脚) 本体 1031.7 vs 焊盘  957.6   +74.1
    SN74HC157N    (16脚) 本体  816.8 vs 焊盘  763.0   +53.8
    CD74HC283E    (16脚) 本体  797.4 vs 焊盘  763.0   +34.4
    SN74HC86N     (14脚) 本体  798.5 vs 焊盘  663.0  +135.5
  按焊盘算"零重叠"时，本体实际重叠 23 对 —— 上下相邻芯片的端部压在一起。

方法：序列对（sequence pair）表示
  * 用两个排列 (Γ+, Γ-) 表示任意无重叠的矩形布局
  * 构造成立：a 在 b 左边 iff a 在 Γ+ 和 Γ- 中都排在 b 前
              a 在 b 上方 iff a 在 Γ+ 中排在 b 后、在 Γ- 中排在 b 前
  * 因此**任何**序列对都对应零重叠布局 —— 搜索只需优化紧凑度，不必修复重叠
  * 用模拟退火调 Γ+/Γ- 和每片的朝向

目标：
  1. 布局包围盒塞进可用区（硬约束，超了给重罚）
  2. 加权连接距离最小（决定走线难度）
  3. 间距 gap 通过矩形膨胀实现（每片 +gap 再摆，中心不变）

用法：
  python -I reconcile/pack_sp.py --verified .work/B04-2_verified.json --gap 10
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


def place_sp(gp, gm, rects):
    """由序列对算出坐标。rects: [(w,h)]。返回 (xs, ys)。

    序列对语义（标准定义，Γ+ = gp，Γ- = gm，位置越小越靠前）：
      i 在 j 左边  <=>  pp[i]<pp[j] 且 pm[i]<pm[j]
      i 在 j 下方  <=>  pp[i]<pp[j] 且 pm[i]>pm[j]

    两条约束都要求 pp[i]<pp[j]，所以按 Γ+ 位置递增遍历即为合法拓扑序。
    """
    n = len(rects)
    pp = [0] * n
    pm = [0] * n
    for i, v in enumerate(gp):
        pp[v] = i
    for i, v in enumerate(gm):
        pm[v] = i

    hsucc = [[] for _ in range(n)]
    vsucc = [[] for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if pp[i] < pp[j] and pm[i] < pm[j]:
                hsucc[i].append(j)
            elif pp[i] < pp[j] and pm[i] > pm[j]:
                vsucc[i].append(j)

    order = sorted(range(n), key=lambda i: pp[i])
    xs = [0.0] * n
    ys = [0.0] * n
    for a in order:
        wa = rects[a][0]
        ha = rects[a][1]
        for b in hsucc[a]:
            v = xs[a] + wa
            if v > xs[b]:
                xs[b] = v
        for b in vsucc[a]:
            v = ys[a] + ha
            if v > ys[b]:
                ys[b] = v
    return xs, ys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verified", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--gap", type=float, default=10.0)
    ap.add_argument("--edge", type=float, default=25.0)
    ap.add_argument("--hdr", type=float, default=215.0)
    ap.add_argument("--iters", type=int, default=60000)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--conn", type=float, default=0.03)
    ap.add_argument("--json")
    a = ap.parse_args()

    V = json.load(open(a.verified, encoding="utf-8"))
    M = json.load(open(a.model, encoding="utf-8"))

    Wb, Hb = M["board_w"], M["board_h"]
    ax0 = a.edge + a.hdr
    ax1 = Wb - a.edge
    ay0 = a.edge
    ay1 = Hb - a.edge
    AW = ax1 - ax0
    AH = ay1 - ay0
    g = a.gap

    # 本体尺寸（rot=0）
    comps = [c for c in V["components"]
             if c["designator"].startswith("U")
             and len(c.get("pads") or []) >= 14]
    names = [c["designator"] for c in comps]
    n = len(names)
    base = {}
    for c in comps:
        b = c["bbox"]
        base[c["designator"]] = (b["maxX"] - b["minX"],
                                 b["maxY"] - b["minY"])

    out("板 %.0f x %.0f  可用 %.0f x %.0f  gap=%.0f  %d 片"
        % (Wb, Hb, AW, AH, g, n))

    idx = {nm: i for i, nm in enumerate(names)}

    # 连接权重（排除电源网）
    wt = collections.Counter()
    for nm, mem in M["nets"].items():
        if nm in ("GND", "+5V", "+VLED"):
            continue
        ds = {idx[x] for x, p in mem if x in idx}
        for p, q in itertools.combinations(sorted(ds), 2):
            wt[(p, q)] += 1
    pairs = list(wt.items())

    def dims_of(orient):
        r = []
        for i, nm in enumerate(names):
            w, h = base[nm]
            if orient[i]:
                w, h = h, w
            r.append((w + g, h + g))
        return r

    def evaluate(gp, gm, orient, detail=False):
        rects = dims_of(orient)
        xs, ys = place_sp(gp, gm, rects)
        bw = max(xs[i] + rects[i][0] for i in range(n))
        bh = max(ys[i] + rects[i][1] for i in range(n))
        ovx = max(0.0, bw - AW)
        ovy = max(0.0, bh - AH)
        area = (bw / AW) * (bh / AH)
        conn = 0.0
        for (p, q), w_ in pairs:
            dx = abs((xs[p] + rects[p][0] / 2) - (xs[q] + rects[q][0] / 2))
            dy = abs((ys[p] + rects[p][1] / 2) - (ys[q] + rects[q][1] / 2))
            conn += w_ * (dx + dy)
        conn /= 1000.0
        E = (ovx + ovy) * 500.0 + area * 60.0 + a.conn * conn
        if detail:
            return E, bw, bh, ovx, ovy, conn
        return E

    def anneal(seed):
        rnd = random.Random(seed)
        gp = list(range(n))
        gm = list(range(n))
        rnd.shuffle(gp)
        rnd.shuffle(gm)
        orient = [rnd.random() < 0.5 for _ in range(n)]
        E = evaluate(gp, gm, orient)
        bg, bm_, bo, bE = list(gp), list(gm), list(orient), E
        T0, T1 = 40.0, 0.02
        for it in range(a.iters):
            T = T0 * (T1 / T0) ** (it / a.iters)
            r = rnd.random()
            if r < 0.45:
                i, j = rnd.sample(range(n), 2)
                gp[i], gp[j] = gp[j], gp[i]
                E2 = evaluate(gp, gm, orient)
                if E2 < E or rnd.random() < math.exp(-(E2 - E) / max(T, 1e-9)):
                    E = E2
                    if E < bE:
                        bE, bg, bm_, bo = E, list(gp), list(gm), list(orient)
                else:
                    gp[i], gp[j] = gp[j], gp[i]
            elif r < 0.75:
                i, j = rnd.sample(range(n), 2)
                gm[i], gm[j] = gm[j], gm[i]
                E2 = evaluate(gp, gm, orient)
                if E2 < E or rnd.random() < math.exp(-(E2 - E) / max(T, 1e-9)):
                    E = E2
                    if E < bE:
                        bE, bg, bm_, bo = E, list(gp), list(gm), list(orient)
                else:
                    gm[i], gm[j] = gm[j], gm[i]
            else:
                i = rnd.randrange(n)
                orient[i] = not orient[i]
                E2 = evaluate(gp, gm, orient)
                if E2 < E or rnd.random() < math.exp(-(E2 - E) / max(T, 1e-9)):
                    E = E2
                    if E < bE:
                        bE, bg, bm_, bo = E, list(gp), list(gm), list(orient)
                else:
                    orient[i] = not orient[i]
        return bE, bg, bm_, bo

    best = None
    for s in range(1, a.seeds + 1):
        E, gp, gm, orient = anneal(s * 17)
        e, bw, bh, ovx, ovy, conn = evaluate(gp, gm, orient, detail=True)
        out("  seed=%-2d E=%8.2f 包围盒 %.0fx%.0f 溢出(%.0f,%.0f)"
            % (s, E, bw, bh, ovx, ovy))
        if best is None or E < best[0]:
            best = (E, gp, gm, orient)

    E, gp, gm, orient = best
    e, bw, bh, ovx, ovy, conn = evaluate(gp, gm, orient, detail=True)
    out("\n最优 E=%.2f 包围盒 %.0f x %.0f  (可用 %.0f x %.0f) 溢出 %.0f/%.0f"
        % (E, bw, bh, AW, AH, ovx, ovy))

    rects = dims_of(orient)
    xs, ys = place_sp(gp, gm, rects)

    # 消除奇异解：把包围盒左上角对齐到可用区左上
    minx = min(xs)
    maxy = max(ys[i] + rects[i][1] for i in range(n))
    placed = []
    for i, nm in enumerate(names):
        w0, h0 = base[nm]
        if orient[i]:
            w0, h0 = h0, w0
        wi, hi = rects[i]
        # 膨胀矩形中心 = 实际芯片中心
        cx = ax0 + (xs[i] - minx) + wi / 2
        cy = ay1 - (maxy - (ys[i] + hi / 2))
        placed.append({"des": nm, "rot": 90 if orient[i] else 0,
                       "cx": round(cx, 2), "cy": round(cy, 2),
                       "w": w0, "h": h0})

    # ---- 本体 bbox 零重叠验证（关键）----
    bad = []
    for i in range(n):
        A = placed[i]
        ax_0, ax_1 = A["cx"] - A["w"] / 2, A["cx"] + A["w"] / 2
        ay_0, ay_1 = A["cy"] - A["h"] / 2, A["cy"] + A["h"] / 2
        for j in range(i + 1, n):
            B = placed[j]
            bx_0, bx_1 = B["cx"] - B["w"] / 2, B["cx"] + B["w"] / 2
            by_0, by_1 = B["cy"] - B["h"] / 2, B["cy"] + B["h"] / 2
            ox = min(ax_1, bx_1) - max(ax_0, bx_0)
            oy = min(ay_1, by_1) - max(ay_0, by_0)
            if ox > 1e-6 and oy > 1e-6:
                bad.append((A["des"], B["des"], round(ox, 2), round(oy, 2)))

    gm_ = []
    for i in range(n):
        for j in range(i + 1, n):
            A, B = placed[i], placed[j]
            gx = max(B["cx"] - B["w"] / 2 - (A["cx"] + A["w"] / 2),
                     A["cx"] - A["w"] / 2 - (B["cx"] + B["w"] / 2))
            gy = max(B["cy"] - B["h"] / 2 - (A["cy"] + A["h"] / 2),
                     A["cy"] - A["h"] / 2 - (B["cy"] + B["h"] / 2))
            gm_.append(max(gx, gy))
    gm_.sort()

    xmin = min(p["cx"] - p["w"] / 2 for p in placed)
    xmax = max(p["cx"] + p["w"] / 2 for p in placed)
    ymin = min(p["cy"] - p["h"] / 2 for p in placed)
    ymax = max(p["cy"] + p["h"] / 2 for p in placed)

    out("\n=== 本体 bbox 验证 ===")
    out("重叠对数: %d" % len(bad))
    for z in bad[:10]:
        out("  %s<->%s x过%.2f y过%.2f" % z)
    out("最小间隙 %.2f mil  中位 %.2f" % (gm_[0], gm_[len(gm_) // 2]))
    out("占用 x[%.1f,%.1f] y[%.1f,%.1f]" % (xmin, xmax, ymin, ymax))
    inside = (xmin >= ax0 - 1e-6 and xmax <= ax1 + 1e-6
              and ymin >= ay0 - 1e-6 and ymax <= ay1 + 1e-6)
    out("全部在可用区: %s" % inside)

    nv = sum(1 for p in placed if p["rot"] == 90)
    out("竖放 %d 片 / 横放 %d 片" % (nv, n - nv))

    if not bad and inside:
        json.dump({"placed": placed, "gap": g, "energy": E},
                  open(".work/B04-2_body_ok.json", "w", encoding="utf-8",
                       newline="\n"), ensure_ascii=False, indent=1)
        out("\n-> .work/B04-2_body_ok.json")
        placed.sort(key=lambda z: (-z["cy"], z["cx"]))
        out("\n%-9s %-4s %9s %9s %8s %8s"
            % ("des", "rot", "cx", "cy", "w", "h"))
        for z in placed:
            out("%-9s %-4d %9.1f %9.1f %8.1f %8.1f"
                % (z["des"], z["rot"], z["cx"], z["cy"], z["w"], z["h"]))
        return 0
    out("\n!! 未取得零重叠可放置解")
    return 2


if __name__ == "__main__":
    sys.exit(main())
