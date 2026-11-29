#!/usr/bin/env python3
"""B04 最终规划：谱排序 + 动态规划切板 + FFDH 实箱验证。

模型（用户定义）：
  板 100x82mm，上下各 2 个独立 30p*2 连接器，正反同位置成对。
  单连接器 60 脚 - 10 电源 = 50 信号  ->  单接缝 2 连接器 = 100 信号网。
  向上组与向下组互相独立，各服务一条不同接缝。

约束：
  1. 尺寸：正面 IC+LED 含 16mil 间隙 66.71M mil2，单板净空 9.396M
  2. 接缝：每一刀 <= 100 信号网
  3. LED 组（LED+Q+限流R+基极R）必须同板，Q/R 在背面

做法：
  - 单元 = IC / LED组 / 散件
  - 超图 -> 加权图 -> 归一化拉普拉斯 Fiedler 向量排序
  - 在该线性序上 DP 切 k 段，硬约束 每段面积<=cap 且 每刀接缝<=T，二分 T
  - 每段用 FFDH 实箱，检查不越界不重叠
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_final.json")

W_MIL = 100.0 * 39.3701
H_MIL = 82.0 * 39.3701
UW = W_MIL - 60.0           # 边距 30
UH = 2825.75 - 402.25       # 连接器带之间净高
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


class Plan:
    def __init__(self, model, geom, ledg):
        self.dev = model["devices"]
        self.nets = model["nets"]
        self.geom = geom
        self.idx = {(d["board"], d["uid"]): i for i, d in enumerate(self.dev)}

        # ---- 单元 ----
        self.unit_of = {}
        self.units = []          # [{kind, members, ref, w, h, area}]
        assigned = set()

        def add(kind, members, ref):
            u = len(self.units)
            for i in members:
                self.unit_of[i] = u
                assigned.add(i)
            w = h = 0.0
            # 正面占位：IC 自身；LED 组取 LED 的 bbox（Q/R 在背面，不占正面）
            front = [i for i in members if self.dev[i]["kind"] in ("IC", "LED")]
            if front:
                g = self.geom.get(self.dev[front[0]]["fp"])
                if g:
                    w, h = g["w0"] + GAP, g["h0"] + GAP
            self.units.append({"kind": kind, "members": list(members),
                               "ref": ref, "w": w, "h": h, "area": w * h})

        for v in ledg.values():
            mem = []
            for k in ("led", "q", "r_led", "r_base"):
                if v.get(k) and tuple(v[k]) in self.idx:
                    mem.append(self.idx[tuple(v[k])])
            if mem:
                add("LEDG", mem, v.get("led_ref"))

        for i, d in enumerate(self.dev):
            if i in assigned or d["kind"] == "CONN":
                continue
            add(d["kind"], [i], d["ref"])

        N = len(self.units)
        # ---- 超图：网 -> 单元集合 ----
        self.hedges = []
        for nm, mem in self.nets.items():
            if ispwr(nm):
                continue
            us = sorted({self.unit_of[i] for i, p in mem if i in self.unit_of})
            if len(us) >= 2:
                self.hedges.append(us)
        out("  单元 %d   超边(信号网) %d" % (N, len(self.hedges)))

        # ---- 单元加权图 ----
        W = np.zeros((N, N), dtype=np.float64)
        for us in self.hedges:
            w = 1.0 / (len(us) - 1)
            for a in range(len(us)):
                for b in range(a + 1, len(us)):
                    W[us[a], us[b]] += w
                    W[us[b], us[a]] += w
        self.W = W
        self.area = np.array([u["area"] for u in self.units])

    # ---------- 排序 ----------
    def fiedler_order(self):
        W = self.W
        d = W.sum(axis=1)
        d[d == 0] = 1e-9
        dm = 1.0 / np.sqrt(d)
        L = np.eye(len(W)) - (dm[:, None] * W * dm[None, :])
        vals, vecs = np.linalg.eigh(L)
        f = vecs[:, 1]
        return list(np.argsort(f))

    def bfs_order(self, seed):
        N = len(self.W)
        seen = [False] * N
        order = []
        q = collections.deque([seed])
        seen[seed] = True
        while q:
            u = q.popleft()
            order.append(u)
            nb = np.argsort(-self.W[u])
            for v in nb:
                if self.W[u, v] <= 0:
                    break
                if not seen[v]:
                    seen[v] = True
                    q.append(v)
        for i in range(N):          # 补不连通残留
            if not seen[i]:
                order.append(i)
        return order

    # ---------- 给定顺序的边界接缝数 ----------
    def cut_profile(self, order):
        N = len(order)
        pos = [0] * N
        for p, u in enumerate(order):
            pos[u] = p
        cnt = np.zeros(N + 1, dtype=np.int32)
        for us in self.hedges:
            lo = min(pos[u] for u in us)
            hi = max(pos[u] for u in us)
            # 该网在 (lo, hi] 每个边界都被切断
            for b in range(lo + 1, hi + 1):
                cnt[b] += 1
        return cnt

    # ---------- DP 切 k 段，硬约束 seam<=T ----------
    def dp_cut(self, order, k, T, cap):
        N = len(order)
        cut = self.cut_profile(order)
        pa = np.concatenate([[0.0], np.cumsum(self.area[order])])
        INF = float("inf")
        # dp[j][p] = 用 j 段覆盖前 p 个单元的最小接缝总和
        dp = np.full((k + 1, N + 1), INF)
        bk = np.full((k + 1, N + 1), -1, dtype=np.int32)
        dp[0][0] = 0.0
        for j in range(1, k + 1):
            for p in range(1, N + 1):
                if j == k and p != N:
                    continue
                if p < N and cut[p] > T:
                    continue
                c = 0.0 if p == N else float(cut[p])
                best, arg = INF, -1
                for q in range(p - 1, -1, -1):
                    a = pa[p] - pa[q]
                    if a > cap:
                        break
                    if j > 1 and q == 0:
                        break
                    v = dp[j - 1][q]
                    if v < INF and v + c < best:
                        best, arg = v + c, q
                dp[j][p] = best
                bk[j][p] = arg
        if dp[k][N] == INF:
            return None
        segs = []
        p = N
        for j in range(k, 0, -1):
            q = int(bk[j][p])
            if q < 0:
                return None
            segs.append(order[q:p])
            p = q
        segs.reverse()
        return segs, float(dp[k][N])

    # ---------- FFDH 装箱 ----------
    @staticmethod
    def ffdh(rects, uw, uh):
        """rects: [(w,h,tag)] -> (ok, shelves, used_w, used_h)"""
        items = sorted(rects, key=lambda z: (-z[1], -z[0]))
        shelves = []      # [row_h, used_w, [items]]
        for w, h, tag in items:
            placed = False
            for s in shelves:
                if s[0] >= h and s[1] + w <= uw:
                    s[2].append((w, h, tag, s[1], 0.0))
                    s[1] += w
                    placed = True
                    break
            if placed:
                continue
            if shelves and sum(s[0] for s in shelves) + h > uh:
                return False, shelves, 0.0, 0.0
            if w > uw or h > uh:
                return False, shelves, 0.0, 0.0
            shelves.append([h, w, [(w, h, tag, 0.0, 0.0)]])
        used = sum(s[0] for s in shelves)
        mx = max((s[1] for s in shelves), default=0.0)
        return used <= uh and mx <= uw, shelves, mx, used

    def pack_board(self, seg):
        rects = []
        for u in seg:
            un = self.units[u]
            if un["w"] > 0:
                rects.append((un["w"], un["h"], u))
        ok, shelves, mw, mh = self.ffdh(rects, UW, UH)
        return ok, rects, mw, mh

    def group_order(self):
        """按原板聚簇：原板内部 Fiedler 排序，块之间按原板间耦合强度排序。"""
        unit_board = {}
        for u, un in enumerate(self.units):
            c = collections.Counter(self.dev[i]["board"] for i in un["members"])
            unit_board[u] = c.most_common(1)[0][0]
        boards = sorted(set(unit_board.values()))
        # 板间耦合
        bw = collections.Counter()
        for us in self.hedges:
            bs = sorted({unit_board[u] for u in us})
            for a in range(len(bs)):
                for b in range(a + 1, len(bs)):
                    bw[(bs[a], bs[b])] += 1
                    bw[(bs[b], bs[a])] += 1
        # 贪心链：从耦合总和最大的板起
        tot = collections.Counter()
        for (a, b), w in bw.items():
            tot[a] += w
        cur = max(boards, key=lambda x: tot[x])
        chain = [cur]
        while len(chain) < len(boards):
            rest = [b for b in boards if b not in chain]
            nxt = max(rest, key=lambda b: bw.get((chain[-1], b), 0))
            chain.append(nxt)
        # 每块内部 Fiedler
        order = []
        for b in chain:
            us = [u for u in range(len(self.units)) if unit_board[u] == b]
            if len(us) == 1:
                order.extend(us)
                continue
            sub = self.W[np.ix_(us, us)]
            d = sub.sum(axis=1)
            d[d == 0] = 1e-9
            dm = 1.0 / np.sqrt(d)
            L = np.eye(len(us)) - (dm[:, None] * sub * dm[None, :])
            vals, vecs = np.linalg.eigh(L)
            f = vecs[:, 1]
            order.extend([us[i] for i in np.argsort(f)])
        return order


def main():
    model = json.load(open(MODEL, encoding="utf-8"))
    geom = json.load(open(GEOM, encoding="utf-8"))
    ledg = json.load(open(LEDG, encoding="utf-8"))

    out("=" * 104)
    out("B04 规划（单接缝硬上限 %d 信号网）" % SEAM_CAP)
    out("=" * 104)
    P = Plan(model, geom, ledg)
    N = len(P.units)
    tot = float(P.area.sum())
    kmin = math.ceil(tot / CAP)
    out("  正面面积 %.3fM mil2   单板净空 %.4fM   面积下界 %d 板"
        % (tot / 1e6, CAP / 1e6, kmin))
    out("  板上净空 %.0f x %.0f mil" % (UW, UH))

    # 候选序
    orders = {}
    orders["fiedler"] = P.fiedler_order()
    orders["board_group"] = P.group_order()
    # BFS 从度数最高的几个点出发
    deg = P.W.sum(axis=1)
    for s in np.argsort(-deg)[:6]:
        orders["bfs%d" % s] = P.bfs_order(int(s))

    best = {}
    for k in range(kmin, kmin + 5):
        cand = None
        for name, order in orders.items():
            lo, hi = 0, len(P.hedges)
            # 二分最小可行 T
            fea = None
            while lo <= hi:
                mid = (lo + hi) // 2
                r = P.dp_cut(order, k, mid, CAP)
                if r:
                    fea = (mid, r)
                    hi = mid - 1
                else:
                    lo = mid + 1
            if not fea:
                continue
            T, (segs, ssum) = fea
            # 实箱
            oks, fills, maxseam = [], [], 0
            for i, seg in enumerate(segs):
                ok, rects, mw, mh = P.pack_board(seg)
                oks.append(ok)
                a = sum(w * h for w, h, _ in rects)
                fills.append(a / CAP)
            if not all(oks):
                continue
            cut = P.cut_profile(order)
            seams = []
            p = 0
            for i, seg in enumerate(segs[:-1]):
                p += len(seg)
                seams.append(int(cut[p]))
            maxseam = max(seams) if seams else 0
            score = (maxseam, ssum, -min(fills))
            if cand is None or score < cand[0]:
                cand = (score, name, T, segs, fills, seams)
        if cand:
            best[k] = cand

    out("")
    out("%-3s %-9s %8s %8s %9s %9s %8s" %
        ("板数", "排序", "最小T", "接缝和", "最满板", "最空板", "可行"))
    for k in sorted(best):
        score, name, T, segs, fills, seams = best[k]
        out("%-3d %-9s %8d %8.1f %8.1f%% %8.1f%% %8s"
            % (k, name, T, score[1], 100 * max(fills), 100 * min(fills), "是"))

    if not best:
        out("!! 无可行解")
        return 1

    kpick = min(best)
    score, name, T, segs, fills, seams = best[kpick]
    out("")
    out("=" * 104)
    out("选定 %d 板（排序=%s，最大单刀接缝 %d）" % (kpick, name, T))
    out("=" * 104)
    out("%-4s %4s %4s %5s %8s %8s %8s %8s"
        % ("板", "IC", "LED", "LED组", "正面面积", "填充", "上刀", "下刀"))
    rows = []
    for i, seg in enumerate(segs):
        nic = nled = ngrp = 0
        a = 0.0
        for u in seg:
            un = P.units[u]
            if un["kind"] == "IC":
                nic += 1
            elif un["kind"] == "LED":
                nled += 1
            elif un["kind"] == "LEDG":
                ngrp += 1
            a += un["area"]
        up = seams[i - 1] if i > 0 else 0
        dn = seams[i] if i < len(seams) else 0
        rows.append({"board": i + 1, "ic": nic, "led": nled, "grp": ngrp,
                     "area": a, "fill": a / CAP, "up": up, "dn": dn,
                     "units": [int(u) for u in seg]})
        out("%-4d %4d %4d %5d %7.3fM %7.1f%% %8d %8d"
            % (i + 1, nic, nled, ngrp, a / 1e6, 100 * a / CAP, up, dn))

    out("")
    out("  单刀接缝: %s" % seams)
    out("  最大单刀 %d / %d   总跨板引脚 %d" % (max(seams), SEAM_CAP, sum(seams)))
    # 每板外连信号（去重）
    pos = {}
    for bi, seg in enumerate(segs):
        for u in seg:
            pos[u] = bi
    ext = collections.Counter()
    upn = collections.Counter()
    dnn = collections.Counter()
    for us in P.hedges:
        bs = {pos[u] for u in us}
        if len(bs) < 2:
            continue
        for b in bs:
            ext[b] += 1
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            upn[b] += 1          # 板 b 向下的刀
            dnn[b + 1] += 1      # 板 b+1 向上的刀
    out("")
    out("%-4s %8s %10s %10s %10s" % ("板", "外连网", "向上", "向下", "合计脚位"))
    for r in rows:
        b = r["board"] - 1
        out("%-4d %8d %10d %10d %10d"
            % (r["board"], ext[b], dnn[b], upn[b], dnn[b] + upn[b]))

    # 写盘
    json.dump({
        "uw": UW, "uh": UH, "cap": CAP, "gap": GAP, "seam_cap": SEAM_CAP,
        "n_boards": kpick, "order": name, "max_seam": max(seams),
        "seams": seams,
        "boards": [dict(r, refs=[P.units[u]["ref"] for u in r["units"]],
                        members=[P.units[u]["members"] for u in r["units"]])
                   for r in rows],
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
