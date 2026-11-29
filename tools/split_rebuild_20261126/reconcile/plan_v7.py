#!/usr/bin/env python3
"""B04 规划 v7：行高 DP —— 直接以装箱器算出的行高作为容量度量。

v6 的教训：面积代理不准。实测反例——板只有 16 件、5.86M（62%），
却因为那 16 件含 PDIP-28（685 mil 高）而超行高 123 mil。
面积小 ≠ 装得下。真正的容量度量是 pack_board() 返回的行高。

做法：
  1. 沿"原板聚簇 + 簇内 Fiedler"线性序，切成连续段（板是串行链条）
  2. DP 的容量约束直接调用 pack_board()：行高 <= 2424 才允许该段
     为控制复杂度，先用面积上限剪枝（>= 该段必然装不下），再真装箱
  3. DP 目标：接缝最小，其次板数最少
  4. 输出每件 (x,y,w,h)，逐件校验
"""
from __future__ import annotations

import collections
import math
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_v7.json")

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


def rows_width_aware(items, uw):
    order = sorted(items, key=lambda z: (-z[2], -z[1], z[0]))
    rows = []
    for u, w, h in order:
        if w > uw + 1e-9:
            return None
        best, slack = None, None
        for r in rows:
            if r["h"] < h - 1e-9 or r["w"] + w > uw + 1e-9:
                continue
            s = uw - (r["w"] + w)
            if slack is None or s < slack:
                best, slack = r, s
        if best is None:
            rows.append({"h": h, "w": w, "units": [u]})
        else:
            best["units"].append(u)
            best["w"] += w
    return rows


def pack_board(units, idxs, uw, uh):
    """成行装箱并落坐标。

    所有坐标/尺寸量化到 1 mil 整数：矩形本身已含 16 mil 间隙，
    量化后相邻件之间仍保留真实空隙，不会被浮点或文本舍入弄成"重叠"。
    """
    items = [(u, units[u]["w"], units[u]["h"]) for u in idxs if units[u]["w"] > 0]
    rows = rows_width_aware(items, uw)
    if rows is None:
        return False, [], [], 0.0
    rows.sort(key=lambda r: -r["h"])
    th = sum(r["h"] for r in rows)
    if th > uh + 1e-9:
        return False, rows, [], th
    pl, y = [], 0.0
    for r in rows:
        x = 0.0
        for u in r["units"]:
            w, h = units[u]["w"], units[u]["h"]
            xi, yi = round(x), round(y)
            wi, hi = int(round(w)), int(round(h))
            pl.append((u, xi, yi, wi, hi))
            x += w
        y += r["h"]
    return True, rows, pl, th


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
                    # 尺寸在建模时就取整（向上），全程整数运算：
                    # 后面的行宽累加、坐标推进都不会再因取整溢出。
                    w = math.ceil(gg["w0"]) + GAP
                    h = math.ceil(gg["h0"]) + GAP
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

        def fied(us):
            if len(us) <= 2:
                return list(us)
            sub = self.W[np.ix_(us, us)]
            d = sub.sum(axis=1)
            d[d == 0] = 1e-9
            dm = 1.0 / np.sqrt(d)
            L = np.eye(len(us)) - (dm[:, None] * sub * dm[None, :])
            _, vecs = np.linalg.eigh(L)
            return [us[i] for i in np.argsort(vecs[:, 1])]

        res = {}
        for s in boards:
            ch, order = [s], []
            while len(ch) < len(boards):
                rest = [b for b in boards if b not in ch]
                ch.append(max(rest, key=lambda b: bw.get((ch[-1], b), 0)))
            for b in ch:
                order.extend(fied([u for u in range(len(self.units))
                                   if unit_board[u] == b]))
            res["chain_%s" % s] = order
        d = self.W.sum(axis=1)
        d[d == 0] = 1e-9
        dm = 1.0 / np.sqrt(d)
        L = np.eye(len(self.W)) - (dm[:, None] * self.W * dm[None, :])
        _, vecs = np.linalg.eigh(L)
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


def dp_row_height(order, k, units, uw, uh, cut, T, area, area_cap):
    """DP：容量约束 = 真装箱行高。返回 segs 或 None。"""
    N = len(order)
    pa = np.concatenate([[0.0], np.cumsum(area[order])])
    INF = float("inf")
    cache = {}

    def fits(a, b):
        key = (a, b)
        if key in cache:
            return cache[key]
        ok, rows, pl, th = pack_board(units, order[a:b], uw, uh)
        res = (ok, th, pl)
        cache[key] = res
        return res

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
            q = p - 1
            while q >= 0:
                a = pa[p] - pa[q]
                if a > area_cap:
                    break
                v = dp[j - 1][q]
                if v < INF:
                    ok, th, _ = fits(q, p)
                    if ok:
                        cost = v + c
                        if cost < best:
                            best, arg = cost, q
                q -= 1
            dp[j][p] = best
            bk[j][p] = arg
    if dp[k][N] >= INF:
        return None
    segs, p = [], N
    for j in range(k, 0, -1):
        q = int(bk[j][p])
        if q < 0:
            return None
        segs.append((q, p))
        p = q
    segs.reverse()
    return segs


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))
    M = Model(m, g, lg)

    out("=" * 112)
    out("B04 规划 v7   行高容量 DP   单接缝 <= %d" % SEAM_CAP)
    out("=" * 112)
    tot = float(M.area.sum())
    out("  单元 %d（IC %d / LED组 %d / 散件 %d）  信号网 %d"
        % (len(M.units),
           sum(1 for u in M.units if u["kind"] == "IC"),
           sum(1 for u in M.units if u["kind"] == "LEDG"),
           sum(1 for u in M.units if u["kind"] in ("Q", "R", "LED")),
           len(M.hedges)))
    out("  正面面积 %.3fM   净空 %.0f x %.0f = %.3fM   面积下界 %.2f 板"
        % (tot / 1e6, UW, UH, CAP / 1e6, tot / CAP))

    # 单板最大面积标定：全序一次成行 -> 总行高 -> 真实板数下界
    items = [(u, M.units[u]["w"], M.units[u]["h"])
             for u in range(len(M.units)) if M.units[u]["w"] > 0]
    rows = rows_width_aware(items, UW)
    HSUM = sum(r["h"] for r in rows)
    out("  宽度感知成行：%d 行  总行高 %.0f mil  行高下界 %.2f 板"
        % (len(rows), HSUM, HSUM / UH))
    out("")

    ords = M.orders()
    out("%-3s %-20s %6s %8s %8s %8s %s"
        % ("板数", "排序", "最大刀", "接缝和", "最满", "最空", "装箱"))
    out("-" * 104)

    best = None
    for k in range(int(np.ceil(HSUM / UH)) - 1, 15):
        per = None
        for name, order in ords.items():
            cut = M.cut_profile(order)
            for lo_t in range(40, SEAM_CAP + 1, 4):
                segs = dp_row_height(order, k, M.units, UW, UH, cut, lo_t,
                                     M.area, CAP * 1.02)
                if segs:
                    break
            else:
                continue
            seams = [int(cut[e]) for _, e in segs[:-1]]
            if max(seams, default=0) > SEAM_CAP:
                continue
            fills, ths, pls, okall = [], [], [], True
            for a, b in segs:
                ok, rr, pl, th = pack_board(M.units, order[a:b], UW, UH)
                if not ok:
                    okall = False
                    break
                vok, _ = verify(pl, UW, UH)
                if not vok:
                    okall = False
                    break
                pls.append(pl)
                ths.append(th)
                fills.append(sum(w * h for _, _, _, w, h in pl))
            if not okall:
                continue
            spread = max(ths) - min(ths)
            cand = ((max(seams, default=0), spread), name, order, segs, seams, pls, fills, ths)
            if per is None or cand[0] < per[0]:
                per = cand
        if per:
            sc, name, order, segs, seams, pls, fills, ths = per
            out("%-3d %-20s %6d %8d %7.1f%% %7.1f%% %s"
                % (k, name, sc[0], sum(seams), 100 * max(fills) / CAP,
                   100 * min(fills) / CAP, "全通过"))
            if best is None:
                best = per
        else:
            out("%-3d %-20s %6s %8s %8s %8s %s"
                % (k, "-", "-", "-", "-", "-", "失败"))

    if not best:
        out("\n!! 无可行解")
        return 1

    sc, name, order, segs, seams, pls, fills, ths = best
    k = len(segs)

    pos = {}
    for bi, (a, b) in enumerate(segs):
        for u in order[a:b]:
            pos[u] = bi
    for u in range(len(M.units)):
        if u in pos:
            continue
        votes = collections.Counter()
        for us in M.hedges:
            if u in us:
                for v in us:
                    if v != u and v in pos:
                        votes[pos[v]] += 1
        pos[u] = votes.most_common(1)[0][0] if votes else 0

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

    out("")
    out("=" * 112)
    out("【结果】%d 板   排序=%s   最大单刀接缝 %d / %d   接缝总和 %d"
        % (k, name, max(seams), SEAM_CAP, sum(seams)))
    out("=" * 112)
    out("%-4s %4s %5s %6s %9s %8s %7s | %6s %6s %6s %6s"
        % ("板", "IC", "LED组", "散件", "正面面积", "行高", "填充",
           "向上", "向下", "外连", "余量"))

    boards_out = []
    for bi, (a, b) in enumerate(segs):
        idxs = order[a:b]
        ok, rr, pl, th = pack_board(M.units, idxs, UW, UH)
        vok, why = verify(pl, UW, UH)
        nic = sum(1 for u, *_ in pl if M.units[u]["kind"] == "IC")
        nled = sum(1 for u, *_ in pl if M.units[u]["kind"] == "LEDG")
        nsf = len(idxs) - nic - nled
        ar = sum(w * h for _, _, _, w, h in pl)
        out("%-4d %4d %5d %6d %8.3fM %8.0f %6.1f%% | %6d %6d %6d %6d"
            % (bi + 1, nic, nled, nsf, ar / 1e6, th, 100 * ar / CAP,
               up[bi], dn[bi], ext[bi], SEAM_CAP - max(up[bi], dn[bi])))
        if not (ok and vok):
            out("   !! %s" % why)
        boards_out.append({
            "board": bi + 1, "ic": nic, "ledg": nled, "spare": nsf,
            "area": ar, "area_frac": ar / CAP, "row_h": th,
            "up": up[bi], "dn": dn[bi], "ext": ext[bi],
            "units": [int(u) for u in idxs],
            "refs": [M.units[u]["ref"] for u in idxs],
            # 坐标已是 1 mil 整数（见 pack_board），间隙为真实间距
            "place": [{"u": int(u), "x": int(x), "y": int(y),
                       "w": int(w), "h": int(h)}
                      for u, x, y, w, h in pl],
        })

    out("")
    out("  各刀接缝: %s" % seams)
    out("  最大单刀 %d / %d    全体跨板引脚 %d" % (max(seams), SEAM_CAP, sum(seams)))
    out("  最紧的板余量 %d 脚" % min(SEAM_CAP - max(up[b], dn[b]) for b in range(k)))

    json.dump({
        "w_mil": W_MIL, "h_mil": H_MIL, "uw": UW, "uh": UH, "cap": CAP,
        "gap": GAP, "seam_cap": SEAM_CAP, "n_boards": k, "order": name,
        "seams": seams, "max_seam": max(seams), "boards": boards_out,
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
