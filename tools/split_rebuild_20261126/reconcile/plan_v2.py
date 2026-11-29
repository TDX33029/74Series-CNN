#!/usr/bin/env python3
"""B04 规划 v2：均衡面积 DP + 天际线实箱。

目标：在"每接缝 <= 100 信号网"硬约束下，用最少板数装下全部器件，
并给出每板实际可达的装箱结果（不重叠、不越界）。

关键修正（相对 v1）：
  - LED 组单元按 LED 的 bbox 计面积（v1 漏算，导致下界算成 7 板）
  - DP 目标改为：面积均衡 + 接缝最小，避免出现 99.9%/0% 的极端分段
  - 装箱用天际线（skyline），货架法在 80%+ 填充率下必失败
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
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_v2.json")

W_MIL = 100.0 * 39.3701
H_MIL = 82.0 * 39.3701
EDGE = 30.0
CONN_T = 390.5
CONN_Y0 = 11.75                 # 下连接器带
CONN_Y1 = 402.25
UW = W_MIL - 2 * EDGE           # 3877
UY0 = CONN_Y1
UY1 = H_MIL - CONN_Y1
UH = UY1 - UY0                  # 2423.5
CAP = UW * UH
GAP = 16.0
SEAM_CAP = 100
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
PACK_HI = 0.90                  # 单板最高允许填充率（天际线实测可做到）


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

        self.unit_of = {}
        self.units = []
        assigned = set()

        def add(kind, members, ref):
            u = len(self.units)
            for i in members:
                self.unit_of[i] = u
                assigned.add(i)
            w = h = 0.0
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
        self.hedges = []
        for nm, mem in self.nets.items():
            if ispwr(nm):
                continue
            us = sorted({self.unit_of[i] for i, p in mem if i in self.unit_of})
            if len(us) >= 2:
                self.hedges.append(us)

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
    def group_order(self):
        unit_board = {}
        for u, un in enumerate(self.units):
            c = collections.Counter(self.dev[i]["board"] for i in un["members"])
            unit_board[u] = c.most_common(1)[0][0]
        boards = sorted(set(unit_board.values()))
        bw = collections.Counter()
        for us in self.hedges:
            bs = sorted({unit_board[u] for u in us})
            for a in range(len(bs)):
                for b in range(a + 1, len(bs)):
                    bw[(bs[a], bs[b])] += 1
                    bw[(bs[b], bs[a])] += 1
        tot = collections.Counter()
        for (a, b), w in bw.items():
            tot[a] += w
        cur = max(boards, key=lambda x: tot[x])
        chain = [cur]
        while len(chain) < len(boards):
            rest = [b for b in boards if b not in chain]
            chain.append(max(rest, key=lambda b: bw.get((chain[-1], b), 0)))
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

    def fiedler_order(self):
        W = self.W
        d = W.sum(axis=1)
        d[d == 0] = 1e-9
        dm = 1.0 / np.sqrt(d)
        L = np.eye(len(W)) - (dm[:, None] * W * dm[None, :])
        vals, vecs = np.linalg.eigh(L)
        return list(np.argsort(vecs[:, 1]))

    def cut_profile(self, order):
        N = len(order)
        pos = [0] * N
        for p, u in enumerate(order):
            pos[u] = p
        cnt = np.zeros(N + 1, dtype=np.int32)
        for us in self.hedges:
            lo = min(pos[u] for u in us)
            hi = max(pos[u] for u in us)
            cnt[lo + 1:hi + 1] += 1
        return cnt

    # ---------- 均衡 DP ----------
    def dp_cut(self, order, k, T, hi_frac=0.90, lo_frac=0.35):
        N = len(order)
        cut = self.cut_profile(order)
        pa = np.concatenate([[0.0], np.cumsum(self.area[order])])
        total = pa[N]
        target = total / k
        hi = CAP * hi_frac
        lo = CAP * lo_frac
        INF = float("inf")
        dp = np.full((k + 1, N + 1), INF)
        bk = np.full((k + 1, N + 1), -1, dtype=np.int32)
        dp[0][0] = 0.0
        for j in range(1, k + 1):
            last = (j == k)
            for p in range(1, N + 1):
                if last and p != N:
                    continue
                if not last and p == N:
                    continue
                c = 0.0 if p == N else float(cut[p])
                best, arg = INF, -1
                for q in range(p - 1, -1, -1):
                    a = pa[p] - pa[q]
                    if a > hi:
                        break
                    if a < lo and q != 0 and not last:
                        continue
                    v = dp[j - 1][q]
                    if v >= INF:
                        continue
                    # 接缝代价 + 面积偏离目标代价
                    cost = v + c + 0.35 * abs(a - target) / target * 10.0
                    if cost < best:
                        best, arg = cost, q
                dp[j][p] = best
                bk[j][p] = arg
        if dp[k][N] >= INF:
            return None
        segs, p = [], N
        for j in range(k, 0, -1):
            q = int(bk[j][p])
            if q < 0:
                return None
            segs.append(order[q:p])
            p = q
        segs.reverse()
        return segs

    # ---------- 天际线装箱 ----------
    @staticmethod
    def skyline(rects, uw, uh):
        """返回 (ok, placements[(tag,x,y,w,h)], used_w, used_h)"""
        items = sorted(rects, key=lambda z: (-z[1], -z[0]))
        sky = [(0.0, uw, 0.0)]        # (x, width, y)
        placed = []
        for w, h, tag in items:
            if w > uw or h > uh:
                return False, [], 0, 0
            best = None
            for i in range(len(sky)):
                x = sky[i][0]
                if x + w > uw:
                    continue
                y = 0.0
                rem = w
                j = i
                ok = True
                while rem > 0:
                    if j >= len(sky):
                        ok = False
                        break
                    y = max(y, sky[j][2])
                    rem -= sky[j][1]
                    j += 1
                if not ok or y + h > uh:
                    continue
                if best is None or (y, x) < (best[0], best[1]):
                    best = (y, x)
            if best is None:
                return False, [], 0, 0
            y, x = best
            # 落子
            new = []
            for s in sky:
                sx, sw, sy = s
                if sx + sw <= x or sx >= x + w:
                    new.append(s)
                    continue
                if sx < x:
                    new.append((sx, x - sx, sy))
                if sx + sw > x + w:
                    new.append((x + w, sx + sw - (x + w), sy))
            new.append((x, w, y + h))
            new.sort()
            # 合并同高相邻
            mg = []
            for s in new:
                if mg and abs(mg[-1][2] - s[2]) < 1e-9 and abs(mg[-1][0] + mg[-1][1] - s[0]) < 1e-9:
                    mg[-1] = (mg[-1][0], mg[-1][1] + s[1], mg[-1][2])
                else:
                    mg.append(s)
            sky = mg
            placed.append((tag, x, y, w, h))
        used_h = max((p[2] + p[4] for p in placed), default=0.0)
        used_w = max((p[1] + p[3] for p in placed), default=0.0)
        return True, placed, used_w, used_h

    def pack_board(self, seg):
        rects = [(self.units[u]["w"], self.units[u]["h"], u)
                 for u in seg if self.units[u]["w"] > 0]
        return self.skyline(rects, UW, UH)

    def check_placement(self, placed):
        for i in range(len(placed)):
            _, x1, y1, w1, h1 = placed[i]
            if x1 < -1e-6 or y1 < -1e-6 or x1 + w1 > UW + 1e-6 or y1 + h1 > UH + 1e-6:
                return False, "越界"
            for j in range(i + 1, len(placed)):
                _, x2, y2, w2, h2 = placed[j]
                if x1 < x2 + w2 - 1e-6 and x2 < x1 + w1 - 1e-6 and \
                   y1 < y2 + h2 - 1e-6 and y2 < y1 + h1 - 1e-6:
                    return False, "重叠"
        return True, ""


def main():
    model = json.load(open(MODEL, encoding="utf-8"))
    geom = json.load(open(GEOM, encoding="utf-8"))
    ledg = json.load(open(LEDG, encoding="utf-8"))

    out("=" * 108)
    out("B04 规划 v2   单接缝硬上限 %d 信号网（2 连接器 x 50）" % SEAM_CAP)
    out("=" * 108)
    P = Plan(model, geom, ledg)
    N = len(P.units)
    kind = collections.Counter(u["kind"] for u in P.units)
    out("  单元 %d  %s   超边(信号网) %d" % (N, dict(kind), len(P.hedges)))
    tot = float(P.area.sum())
    out("  正面占位 %.3fM mil2（含 %d mil 间隙）  单板净空 %.4fM  面积下界 %.2f 板"
        % (tot / 1e6, GAP, CAP / 1e6, tot / CAP))
    out("  净空区 %.0f x %.0f mil（y %.1f..%.1f）" % (UW, UH, UY0, UY1))

    orders = {"group": P.group_order(), "fiedler": P.fiedler_order()}

    out("")
    hdr = "%-3s %-8s %6s %7s %8s %9s %9s %8s" % (
        "板数", "排序", "最大刀", "接缝和", "装箱", "最满", "最空", "判定")
    out(hdr)
    out("-" * len(hdr))

    results = {}
    for k in range(7, 14):
        best = None
        for name, order in orders.items():
            for hi_frac in (0.92, 0.88, 0.84):
                segs = P.dp_cut(order, k, SEAM_CAP, hi_frac)
                if not segs:
                    continue
                fills, seams, okall = [], [], True
                cut = P.cut_profile(order)
                p, maxseam = 0, 0
                for i, seg in enumerate(segs):
                    ok, placed, uw2, uh2 = P.pack_board(seg)
                    if not ok:
                        okall = False
                        break
                    gok, why = P.check_placement(placed)
                    if not gok:
                        okall = False
                        break
                    a = sum(self_w * self_h for _, _, _, self_w, self_h in placed)
                    fills.append(a / CAP)
                    if i < len(segs) - 1:
                        p += len(seg)
                        seams.append(int(cut[p]))
                        maxseam = max(maxseam, seams[-1])
                if not okall or not fills:
                    continue
                if maxseam > SEAM_CAP:
                    continue
                score = (len(segs), maxseam)
                cand = (score, name, segs, fills, seams, maxseam)
                if best is None or score < best[0]:
                    best = cand
        if best:
            score, name, segs, fills, seams, maxseam = best
            results[k] = best
            out("%-3d %-8s %6d %7d %8s %8.1f%% %8.1f%% %8s"
                % (k, name, maxseam, sum(seams), "全通过",
                   100 * max(fills), 100 * min(fills), "可行"))
        else:
            out("%-3d %-8s %6s %7s %8s %9s %9s %8s"
                % (k, "-", "-", "-", "失败", "-", "-", "不可行"))

    if not results:
        out("")
        out("!! 在接缝 <= %d 约束下无可行解" % SEAM_CAP)
        return 1

    kpick = min(results)
    score, name, segs, fills, seams, maxseam = results[kpick]

    out("")
    out("=" * 108)
    out("【结论】%d 板（接缝上限 %d，实测最大单刀 %d）" % (kpick, SEAM_CAP, maxseam))
    out("=" * 108)

    pos = {}
    for bi, seg in enumerate(segs):
        for u in seg:
            pos[u] = bi
    ext = collections.Counter()
    dn = collections.Counter()
    up = collections.Counter()
    for us in P.hedges:
        bs = {pos[u] for u in us}
        if len(bs) < 2:
            continue
        for b in bs:
            ext[b] += 1
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            dn[b] += 1
            up[b + 1] += 1

    out("%-4s %4s %4s %5s %9s %7s %7s %7s %7s %7s"
        % ("板", "IC", "LED", "LED组", "正面面积", "填充", "向上", "向下", "外连网", "空余"))
    rows = []
    for i, seg in enumerate(segs):
        nic = sum(1 for u in seg if P.units[u]["kind"] == "IC")
        nled = sum(1 for u in seg if P.units[u]["kind"] == "LEDG")
        nsf = sum(1 for u in seg if P.units[u]["kind"] in ("Q", "R"))
        a = sum(P.units[u]["area"] for u in seg)
        r = {"board": i + 1, "ic": nic, "ledg": nled, "spare": nsf,
             "area": a, "fill": a / CAP,
             "up": up[i], "dn": dn[i], "ext": ext[i],
             "units": [int(u) for u in seg],
             "box": [[P.units[u]["ref"], round(P.units[u]["w"], 1),
                      round(P.units[u]["h"], 1)] for u in seg]}
        rows.append(r)
        out("%-4d %4d %4d %5d %8.3fM %6.1f%% %7d %7d %7d %6.1f%%"
            % (i + 1, nic, nled, nsf, a / 1e6, 100 * a / CAP,
               up[i], dn[i], ext[i], 100 * (1 - a / CAP)))

    out("")
    out("  各刀接缝: %s" % seams)
    out("  最大单刀 %d / %d" % (maxseam, SEAM_CAP))
    out("  全体跨板引脚总数（=各刀之和）%d" % sum(seams))
    out("  每板向上/向下各 100 脚位，已用最多的板: 上 %d 下 %d"
        % (max(up.values()), max(dn.values())))

    json.dump({
        "w_mil": W_MIL, "h_mil": H_MIL, "uw": UW, "uh": UH, "cap": CAP,
        "gap": GAP, "seam_cap": SEAM_CAP, "n_boards": kpick,
        "order": name, "seams": seams, "max_seam": maxseam,
        "boards": rows,
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
