#!/usr/bin/env python3
"""B04 规划 v5：平衡最小割分区 + 每板行装箱 + 局部搬移。

为什么要换算法（v1-v4 的教训）：
  v3/v4 用"一条线性序 + DP 切 k 段"。它把分区位置锁死在若干固定边界上，
  一旦某个必经边界恰好跨了很多网，就整题无解 —— 而实际是可以从邻板借器件绕开的。
  而且"每板行高 <= 2424"在固定序上几乎是恰好凑整，任何调整都会溢出。

v5 做法：
  1. 单元化：LED 组（LED+Q+限流R+基极R）捆成一个单元；IC 单独；散件单独
  2. 每板容量：正面占位面积 + 行装箱实测（不是面积估算）
  3. 递归二分：每次把当前集合按网表切成两块，面积尽量均衡（带容差）
  4. 二分时用谱向量 + 在谱序上扫描最优切点（最小割 / 面积约束）
  5. 到底层得到 k 块后，做局部搬移：把某单元从板 a 移到板 b，
     若接缝下降且两板仍可装箱则接受
  6. 输出每板每件 (x,y,w,h)，逐件校验

接缝约束：每刀 <= 100。
装箱约束：行分解，行宽 <= 3877，板内行高 <= 2424。
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_v5.json")

MM = 39.3701
W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
EDGE = 30.0
CONN_Y = 402.25
UW = W_MIL - 2 * EDGE
UH = H_MIL - 2 * CONN_Y
CAP = UW * UH
GAP = 16.0
SEAM_CAP = 100
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


# ---------------------------------------------------------------- 装箱
def row_pack(items, uw, uh, gap_h=0.0):
    """items: [(u,w,h)] 按高度降序分行。返回 (ok, rows, placed)
    rows = [[(u,x,y,w,h)]]"""
    if not items:
        return True, [], []
    order = sorted(items, key=lambda z: (-z[2], -z[1]))
    rows, cur, cw, ch = [], [], 0.0, 0.0
    for u, w, h in order:
        if w > uw + 1e-9 or h > uh + 1e-9:
            return False, [], []
        if cur and cw + w > uw + 1e-9:
            rows.append((cur, cw, ch))
            cur, cw, ch = [], 0.0, 0.0
        cur.append((u, w, h))
        cw += w
        ch = max(ch, h)
    if cur:
        rows.append((cur, cw, ch))
    tot_h = sum(r[2] for r in rows) + gap_h * (len(rows) - 1 if rows else 0)
    if tot_h > uh + 1e-9:
        return False, [], []
    placed, y = [], 0.0
    for cur, cw, ch in rows:
        x = 0.0
        for u, w, h in cur:
            placed.append((u, x, y, w, h))
            x += w
        y += ch + gap_h
    return True, rows, placed


def verify(pl, uw, uh):
    for i in range(len(pl)):
        u1, x1, y1, w1, h1 = pl[i]
        if x1 < -1e-6 or y1 < -1e-6 or x1 + w1 > uw + 1e-6 or y1 + h1 > uh + 1e-6:
            return False, "越界"
        for j in range(i + 1, len(pl)):
            u2, x2, y2, w2, h2 = pl[j]
            if x1 < x2 + w2 - 1e-6 and x2 < x1 + w1 - 1e-6 and \
               y1 < y2 + h2 - 1e-6 and y2 < y1 + h1 - 1e-6:
                return False, "重叠"
    return True, ""


def board_ok(units, idxs, uw, uh):
    items = [(u, units[u]["w"], units[u]["h"]) for u in idxs if units[u]["w"] > 0]
    ok, rows, placed = row_pack(items, uw, uh)
    return ok, placed


# ---------------------------------------------------------------- 模型
class Model:
    def __init__(self, m, g, lg):
        self.dev, self.nets, self.geom = m["devices"], m["nets"], g
        self.idx = {(d["board"], d["uid"]): i for i, d in enumerate(self.dev)}
        self.units, self.unit_of = [], {}
        assigned = set()

        def add(kind, members, ref):
            u = len(self.units)
            for i in members:
                self.unit_of[i] = u
                assigned.add(i)
            w = h = 0.0
            front = [i for i in members if self.dev[i]["kind"] in ("IC", "LED")]
            if front:
                gg = self.geom.get(self.dev[front[0]]["fp"])
                if gg:
                    w, h = gg["w0"] + GAP, gg["h0"] + GAP
            self.units.append({"kind": kind, "members": list(members), "ref": ref,
                               "w": w, "h": h, "area": w * h})

        for v in lg.values():
            mem = [self.idx[tuple(v[k])] for k in ("led", "q", "r_led", "r_base")
                   if v.get(k) and tuple(v[k]) in self.idx]
            if mem:
                add("LEDG", mem, v.get("led_ref"))
        for i, d in enumerate(self.dev):
            if i not in assigned and d["kind"] != "CONN":
                add(d["kind"], [i], d["ref"])

        self.hedges = []
        for nm, mem in self.nets.items():
            if ispwr(nm):
                continue
            us = sorted({self.unit_of[i] for i, p in mem if i in self.unit_of})
            if len(us) >= 2:
                self.hedges.append(us)

        N = len(self.units)
        W = np.zeros((N, N))
        for us in self.hedges:
            w = 1.0 / (len(us) - 1)
            for a in range(len(us)):
                for b in range(a + 1, len(us)):
                    W[us[a], us[b]] += w
                    W[us[b], us[a]] += w
        self.W = W
        self.area = np.array([u["area"] for u in self.units])
        # 单元 -> 超边索引
        self.unit_hedges = collections.defaultdict(list)
        for hi_, us in enumerate(self.hedges):
            for u in us:
                self.unit_hedges[u].append(hi_)

    def seam_count(self, assign, nboards):
        """assign: unit -> board。返回每条接缝的网数列表"""
        res = []
        left = set()
        members = [set() for _ in range(nboards)]
        for u, b in assign.items():
            members[b].add(u)
        for b in range(nboards - 1):
            left |= members[b]
            c = 0
            for us in self.hedges:
                s = set(us)
                if s & left and s - left:
                    c += 1
            res.append(c)
        return res

    def seam_total(self, assign, nboards):
        return sum(self.seam_count(assign, nboards))


def spectral_split(M, group, W, area, target_frac):
    """把 group 切成两块，面积比尽量接近 target_frac。返回 (A,B)"""
    n = len(group)
    if n <= 1:
        return list(group), []
    if n == 2:
        a = [group[0]]
        b = [group[1]]
        return a, b
    loc = {u: i for i, u in enumerate(group)}
    sub = W[np.ix_(group, group)]
    d = sub.sum(axis=1)
    d[d == 0] = 1e-9
    dm = 1.0 / np.sqrt(d)
    L = np.eye(n) - (dm[:, None] * sub * dm[None, :])
    vals, vecs = np.linalg.eigh(L)
    f = vecs[:, 1]
    order_local = list(np.argsort(f))          # 局部下标
    a_area = np.array([area[group[i]] for i in order_local])
    cum = np.cumsum(a_area)
    tot = cum[-1]
    if tot <= 0:
        cut = n // 2
    else:
        # 在谱序上找最接近目标面积的分点
        best, cut = None, max(1, n // 2)
        for i in range(1, n):
            frac = cum[i - 1] / tot
            err = abs(frac - target_frac)
            if best is None or err < best:
                best, cut = err, i
    A = [group[order_local[i]] for i in range(cut)]
    B = [group[order_local[i]] for i in range(cut, n)]
    return A, B


def bisect(M, group, k, W, area, tot_area):
    """递归二分到 k 块，按面积均衡。返回 list of list"""
    if k <= 1:
        return [list(group)]
    a_area = float(sum(area[u] for u in group))
    # 本层要切出 left_k 块
    left_k = k // 2
    right_k = k - left_k
    frac = left_k / k
    A, B = spectral_split(M, group, W, area, frac)
    if not A or not B:
        # 面积退化：按数量均分
        n = len(group)
        c = max(1, min(n - 1, int(round(n * frac))))
        A, B = list(group[:c]), list(group[c:])
    return bisect(M, A, left_k, W, area, tot_area) + \
        bisect(M, B, right_k, W, area, tot_area)


def improve(M, assign, k, units, uw, uh, iters=6):
    """局部搬移：把单元从板 a 移到板 b，若总接缝下降且两板都可装箱则接受。"""
    nboard = [0] * k
    for u, b in assign.items():
        nboard[b] += 1
    cur = M.seam_total(assign, k)
    for it in range(iters):
        improved = False
        order = list(assign)
        random.shuffle(order)
        for u in order:
            b0 = assign[u]
            if nboard[b0] <= 1:
                continue
            # 只看与 u 有网相连的邻板
            nb = collections.Counter()
            for hi_ in M.unit_hedges[u]:
                for v in M.hedges[hi_]:
                    if v != u:
                        nb[assign[v]] += 1
            for b1, _ in nb.most_common(4):
                if b1 == b0:
                    continue
                assign[u] = b1
                new = M.seam_total(assign, k)
                if new >= cur:
                    assign[u] = b0
                    continue
                # 校验两块板仍可装
                a_ok, _ = board_ok(units, [x for x, bb in assign.items() if bb == b0], uw, uh)
                if not a_ok:
                    assign[u] = b0
                    continue
                b_ok, _ = board_ok(units, [x for x, bb in assign.items() if bb == b1], uw, uh)
                if not b_ok:
                    assign[u] = b0
                    continue
                nboard[b0] -= 1
                nboard[b1] += 1
                cur = new
                improved = True
                break
        out("      局部搬移 第 %d 轮  总接缝 %d" % (it + 1, cur))
        if not improved:
            break
    return assign, cur


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))
    M = Model(m, g, lg)
    random.seed(20261129)

    out("=" * 112)
    out("B04 规划 v5   平衡最小割分区 + 行装箱   单接缝 <= %d" % SEAM_CAP)
    out("=" * 112)
    tot = float(M.area.sum())
    kinds = collections.Counter(u["kind"] for u in M.units)
    out("  单元 %d  %s   信号网 %d" % (len(M.units), dict(kinds), len(M.hedges)))
    out("  正面占位 %.3fM   净空 %.0f x %.0f = %.3fM   面积下界 %.2f 板"
        % (tot / 1e6, UW, UH, CAP / 1e6, tot / CAP))

    allu = list(range(len(M.units)))

    out("")
    out("%-3s %-6s %-7s %-7s %8s %8s %s"
        % ("板数", "最大刀", "接缝和", "超限刀", "最满板", "最空板", "装箱"))
    out("-" * 92)

    best = None
    for k in range(8, 14):
        parts = bisect(M, allu, k, M.W, M.area, tot)
        assign = {}
        for bi, p in enumerate(parts):
            for u in p:
                assign[u] = bi
        seams = M.seam_count(assign, k)
        stat = "初始 max=%d" % max(seams)
        assign, cur = improve(M, assign, k, M.units, UW, UH, iters=4)
        seams = M.seam_count(assign, k)
        oks, fills = [], []
        for bi in range(k):
            idxs = [u for u, b in assign.items() if b == bi]
            ok, pl = board_ok(M.units, idxs, UW, UH)
            if not ok:
                oks.append(False)
                fills.append(0.0)
                continue
            vok, _ = verify(pl, UW, UH)
            oks.append(vok)
            fills.append(sum(w * h for _, _, _, w, h in pl) / CAP)
        if not all(oks):
            out("%-3d %-6s %-7s %-7s %9s %9s %s"
                % (k, str(max(seams)), str(sum(seams)),
                   str(sum(1 for s in seams if s > SEAM_CAP)), "-", "-", "失败"))
            continue
        over = sum(1 for s in seams if s > SEAM_CAP)
        out("%-3d %-6d %-7d %-7d %7.1f%% %7.1f%% %s   (%s)"
            % (k, max(seams), sum(seams), over,
               100 * max(fills), 100 * min(fills), "全通过" if over == 0 else "接缝超限",
               stat))
        if over == 0 and best is None:
            best = (k, assign, seams, fills)

    if not best:
        out("")
        out("!! 无可行解")
        return 1

    k, assign, seams, fills = best
    out("")
    out("=" * 112)
    out("【结果】%d 板   最大单刀接缝 %d / %d   接缝总和 %d"
        % (k, max(seams), SEAM_CAP, sum(seams)))
    out("=" * 112)

    dn = collections.Counter()
    up = collections.Counter()
    ext = collections.Counter()
    for bi in range(k):
        pass
    members = [set() for _ in range(k)]
    for u, b in assign.items():
        members[b].add(u)
    for us in M.hedges:
        bs = {assign[u] for u in us}
        if len(bs) < 2:
            continue
        for b in bs:
            ext[b] += 1
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            dn[b] += 1
            up[b + 1] += 1

    out("%-4s %4s %5s %6s %9s %7s %7s | %6s %6s %6s %6s"
        % ("板", "IC", "LED组", "散件", "正面面积", "行高", "填充", "向上", "向下", "外连", "余量"))
    boards_out = []
    ok_all = True
    for bi in range(k):
        idxs = sorted(u for u, b in assign.items() if b == bi)
        ok, pl = board_ok(M.units, idxs, UW, UH)
        vok, why = verify(pl, UW, UH)
        ok_all = ok_all and ok and vok
        nic = sum(1 for u, *_ in pl if M.units[u]["kind"] == "IC")
        nled = sum(1 for u, *_ in pl if M.units[u]["kind"] == "LEDG")
        nsf = len(idxs) - nic - nled
        a = sum(w * h for _, _, _, w, h in pl)
        uh_used = max((y + h for _, _, y, _, h in pl), default=0.0)
        out("%-4d %4d %5d %6d %8.3fM %7.0f %6.1f%% | %6d %6d %6d %6d"
            % (bi + 1, nic, nled, nsf, a / 1e6, uh_used, 100 * a / CAP,
               up[bi], dn[bi], ext[bi], SEAM_CAP - max(up[bi], dn[bi])))
        if not (ok and vok):
            out("   !! 失败: %s" % why)
        boards_out.append({
            "board": bi + 1, "ic": nic, "ledg": nled, "spare": nsf,
            "area": a, "area_frac": a / CAP, "row_h": uh_used,
            "u": up[bi], "dn": dn[bi], "ext": ext[bi],
            "units": [int(u) for u in idxs],
            "refs": [M.units[u]["ref"] for u in idxs],
            "place": [{"u": int(u), "x": round(x, 1), "y": round(y, 1),
                       "w": round(w, 1), "h": round(h, 1)}
                      for u, x, y, w, h in pl],
        })

    out("")
    out("  各刀接缝: %s" % seams)
    out("  最大单刀 %d / %d" % (max(seams), SEAM_CAP))
    out("  校验: %s" % ("全部通过" if ok_all else "有失败"))

    json.dump({
        "w_mil": W_MIL, "h_mil": H_MIL, "uw": UW, "uh": UH, "cap": CAP,
        "gap": GAP, "seam_cap": SEAM_CAP, "n_boards": k,
        "seams": [int(s) for s in seams], "max_seam": int(max(seams)),
        "boards": boards_out,
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
