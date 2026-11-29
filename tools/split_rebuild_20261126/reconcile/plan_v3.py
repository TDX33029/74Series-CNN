#!/usr/bin/env python3
"""B04 最终规划 v3：几何装箱 + 接缝上限联合求解。

结论框架：
  - 正面 IC(161) + LED(126)，含 16mil 间隙共 66.711M mil2
  - 单板净空 3877 x 2424 = 9.397M mil2（连接器带之间）
  - 面积下界 7.10 板；矩形装箱实测上限约 85% -> 7、8 板物理不可行
  - 接缝硬约束：每刀 <= 100 信号网（= 2 连接器 x 50）

求解：给定 k，用"按原板聚簇 + 块内 Fiedler"的线性序，在序上 DP 切成 k 段，
目标 = 接缝 + 面积均衡；每段用 BLF 实箱校验。取最小可行的 k。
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
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_v3.json")

W_MIL = 100.0 * 39.3701
H_MIL = 82.0 * 39.3701
EDGE = 30.0
CONN_Y0 = 402.25
UW = W_MIL - 2 * EDGE
UH = H_MIL - 2 * CONN_Y0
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


def blf(rects, uw, uh):
    items = sorted(rects, key=lambda z: (-z[1], -z[0]))
    sky = [(0.0, uw, 0.0)]
    placed = []
    for w, h, tag in items:
        if w > uw + 1e-6 or h > uh + 1e-6:
            return False, []
        best = None
        for i in range(len(sky)):
            x = sky[i][0]
            if x + w > uw + 1e-6:
                continue
            y, rem, j = 0.0, w, i
            ok = True
            while rem > 1e-6:
                if j >= len(sky):
                    ok = False
                    break
                y = max(y, sky[j][2])
                rem -= sky[j][1]
                j += 1
            if not ok or y + h > uh + 1e-6:
                continue
            if best is None or (y, x) < best:
                best = (y, x)
        if best is None:
            return False, []
        y, x = best
        new = []
        for sx, sw, sy in sky:
            if sx + sw <= x + 1e-6 or sx >= x + w - 1e-6:
                new.append((sx, sw, sy))
                continue
            if sx < x - 1e-6:
                new.append((sx, x - sx, sy))
            if sx + sw > x + w + 1e-6:
                new.append((x + w, sx + sw - (x + w), sy))
        new.append((x, w, y + h))
        new.sort()
        mg = []
        for s in new:
            if mg and abs(mg[-1][2] - s[2]) < 1e-6 and \
               abs(mg[-1][0] + mg[-1][1] - s[0]) < 1e-6:
                mg[-1] = (mg[-1][0], mg[-1][1] + s[1], mg[-1][2])
            else:
                mg.append(s)
        sky = mg
        placed.append((tag, x, y, w, h))
    return True, placed


def verify(placed, uw, uh):
    for i in range(len(placed)):
        _, x1, y1, w1, h1 = placed[i]
        if x1 < -1e-6 or y1 < -1e-6 or x1 + w1 > uw + 1e-6 or y1 + h1 > uh + 1e-6:
            return False, "越界"
        for j in range(i + 1, len(placed)):
            _, x2, y2, w2, h2 = placed[j]
            if x1 < x2 + w2 - 1e-6 and x2 < x1 + w1 - 1e-6 and \
               y1 < y2 + h2 - 1e-6 and y2 < y1 + h1 - 1e-6:
                return False, "重叠"
    return True, ""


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

    def orders(self):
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

        def chain(start):
            ch = [start]
            while len(ch) < len(boards):
                rest = [b for b in boards if b not in ch]
                ch.append(max(rest, key=lambda b: bw.get((ch[-1], b), 0)))
            return ch

        res = {}
        for s in boards:
            order = []
            for b in chain(s):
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
                order.extend([us[i] for i in np.argsort(vecs[:, 1])])
            res["chain_%s" % s] = order
        # 全局 Fiedler
        d = self.W.sum(axis=1)
        d[d == 0] = 1e-9
        dm = 1.0 / np.sqrt(d)
        L = np.eye(len(self.W)) - (dm[:, None] * self.W * dm[None, :])
        vals, vecs = np.linalg.eigh(L)
        res["fiedler"] = list(np.argsort(vecs[:, 1]))
        return res

    def cut_profile(self, order):
        pos = [0] * len(order)
        for p, u in enumerate(order):
            pos[u] = p
        cnt = np.zeros(len(order) + 1, dtype=np.int32)
        for us in self.hedges:
            lo = min(pos[u] for u in us)
            hi = max(pos[u] for u in us)
            cnt[lo + 1:hi + 1] += 1
        return cnt

    def dp_cut(self, order, k, T, hi_area, target):
        N = len(order)
        cut = self.cut_profile(order)
        pa = np.concatenate([[0.0], np.cumsum(self.area[order])])
        INF = float("inf")
        dp = np.full((k + 1, N + 1), INF)
        bk = np.full((k + 1, N + 1), -1, dtype=np.int32)
        dp[0][0] = 0.0
        for j in range(1, k + 1):
            last = (j == k)
            for p in range(1, N + 1):
                if last and p != N:
                    continue
                c = 0.0 if p == N else float(cut[p])
                if c > T:
                    continue
                best, arg = INF, -1
                for q in range(p - 1, -1, -1):
                    a = pa[p] - pa[q]
                    if a > hi_area:
                        break
                    v = dp[j - 1][q]
                    if v >= INF:
                        continue
                    # 软均衡：偏离目标面积越大代价越高
                    cost = v + c + 0.8 * (abs(a - target) / target) ** 2 * 20.0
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


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))
    M = Model(m, g, lg)

    out("=" * 112)
    out("B04 规划 v3  ——  几何装箱 + 接缝(<=%d) 联合求解" % SEAM_CAP)
    out("=" * 112)
    tot = float(M.area.sum())
    out("  单元 %d  超边(信号网) %d" % (len(M.units), len(M.hedges)))
    out("  正面占位 %.3fM mil2   单板净空 %.3fM   面积下界 %.2f 板"
        % (tot / 1e6, CAP / 1e6, tot / CAP))
    out("")

    ords = M.orders()
    out("%-3s %-11s %6s %7s %8s %8s %8s %8s %s"
        % ("板数", "排序", "最大刀", "接缝和", "装箱", "最满", "最空", "均衡差", "判定"))
    out("-" * 104)

    best = None
    for k in range(7, 13):
        target = tot / k
        per = None
        for name, order in ords.items():
            for hf in (0.99, 0.94, 0.89, 0.85):
                hi_area = min(CAP * hf, target * 1.55)
                segs = M.dp_cut(order, k, SEAM_CAP, hi_area, target)
                if not segs:
                    continue
                cut = M.cut_profile(order)
                p, seams = 0, []
                for i, seg in enumerate(segs[:-1]):
                    p += len(seg)
                    seams.append(int(cut[p]))
                if max(seams, default=0) > SEAM_CAP:
                    continue
                fills, okall = [], True
                for seg in segs:
                    rects = [(M.units[u]["w"], M.units[u]["h"], u)
                             for u in seg if M.units[u]["w"] > 0]
                    ok, placed = blf(rects, UW, UH)
                    if not ok:
                        okall = False
                        break
                    vok, _ = verify(placed, UW, UH)
                    if not vok:
                        okall = False
                        break
                    fills.append(sum(w * h for _, _, _, w, h in placed) / CAP)
                if not okall:
                    continue
                spread = max(fills) - min(fills)
                cand = ((max(seams, default=0), spread), name, segs, seams, fills)
                if per is None or cand[0] < per[0]:
                    per = cand
        if per:
            sc, name, segs, seams, fills = per
            out("%-3d %-11s %6d %7d %8s %7.1f%% %7.1f%% %7.1f%% %s"
                % (k, name, sc[0], sum(seams), "全通过",
                   100 * max(fills), 100 * min(fills), 100 * (max(fills) - min(fills)),
                   "可行"))
            if best is None:
                best = per
        else:
            out("%-3d %-11s %6s %7s %8s %8s %8s %8s %s"
                % (k, "-", "-", "-", "失败", "-", "-", "-", "不可行"))

    if not best:
        out("\n!! 无可行解")
        return 1

    k = 0
    for kk in range(7, 13):
        if best and kk == 0:
            pass
    # 重新确定 best 的 k
    sc, name, segs, seams, fills = best
    k = len(segs)

    out("")
    out("=" * 112)
    out("【结果】%d 板    排序=%s    最大单刀接缝 %d / %d"
        % (k, name, max(seams), SEAM_CAP))
    out("=" * 112)

    pos = {}
    for bi, seg in enumerate(segs):
        for u in seg:
            pos[u] = bi
    ext, dn, up = collections.Counter(), collections.Counter(), collections.Counter()
    for us in M.hedges:
        bs = {pos[u] for u in us}
        if len(bs) < 2:
            continue
        for b in bs:
            ext[b] += 1
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            dn[b] += 1
            up[b + 1] += 1

    out("%-4s %4s %5s %6s %9s %7s | %6s %6s %6s %7s %8s"
        % ("板", "IC", "LED组", "散件", "正面面积", "填充", "向上", "向下", "外连", "余量", "状态"))
    rows = []
    for i, seg in enumerate(segs):
        nic = sum(1 for u in seg if M.units[u]["kind"] == "IC")
        nled = sum(1 for u in seg if M.units[u]["kind"] == "LEDG")
        nsf = sum(1 for u in seg if M.units[u]["kind"] in ("Q", "R", "LED"))
        a = sum(M.units[u]["area"] for u in seg)
        bad = []
        if up[i] > SEAM_CAP or dn[i] > SEAM_CAP:
            bad.append("超限")
        rows.append({"board": i + 1, "ic": nic, "ledg": nled, "spare": nsf,
                     "area": a, "fill": a / CAP, "up": up[i], "dn": dn[i],
                     "ext": ext[i], "units": [int(u) for u in seg],
                     "seams_ok": not bad})
        out("%-4d %4d %5d %6d %8.3fM %6.1f%% | %6d %6d %6d %6d %8s"
            % (i + 1, nic, nled, nsf, a / 1e6, 100 * a / CAP,
               up[i], dn[i], ext[i], SEAM_CAP - max(up[i], dn[i]),
               "OK" if not bad else "超"))

    out("")
    out("  各刀接缝: %s" % seams)
    out("  最大单刀 %d / %d    全体跨板引脚 %d" % (max(seams), SEAM_CAP, sum(seams)))
    out("  板数 %d   （面积下界 %.2f，几何装箱下界 9）" % (k, tot / CAP))

    json.dump({
        "w_mil": W_MIL, "h_mil": H_MIL, "uw": UW, "uh": UH, "cap": CAP,
        "gap": GAP, "seam_cap": SEAM_CAP, "n_boards": k, "order": name,
        "seams": seams, "max_seam": max(seams), "boards": rows,
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
