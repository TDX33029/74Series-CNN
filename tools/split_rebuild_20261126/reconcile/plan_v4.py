#!/usr/bin/env python3
"""B04 规划 v4：行分解 + 行序列切板。

思路（可靠性来源：装箱可行性由构造保证，不靠启发式碰运气）：
  1. 器件单元按"原板聚簇 + 块内 Fiedler"排成一个线性序（保留网表局部性）
  2. 按该序 next-fit 切成**行**：每行宽 <= 3877，行高 = 行内最高件
     DIP-16 = 813x394，一行 4 片占 3252，余 625 正好放 2 颗 LED(306x136)
  3. 行序列再切成**板**：每板行高之和 <= 2424
  4. 在行序列上做 DP：硬约束 每刀接缝 <= 100，目标 板数最少 -> 接缝最省
  5. 输出每板每件的 (x,y,w,h)，逐件校验不重叠不越界

这样只要 DP 找到解，装箱就一定成立（行内每件都按行宽累加过）。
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
OUTP = os.path.join(ROOT, ".work", "auth", "B04_plan_v4.json")

MM = 39.3701
W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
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


def rows_width_aware(items, uw):
    """宽度感知成行：按高度降序，每件找剩余宽度最小的可容行（best-fit）。"""
    order = sorted(items, key=lambda z: (-z[2], -z[1], z[0]))
    rows = []
    for u, w, h in order:
        if w > uw + 1e-9:
            return None
        best, slack = None, None
        for r in rows:
            if r["h"] < h - 1e-9:
                continue
            if r["w"] + w > uw + 1e-9:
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


def row_pack_board(units, idxs, uw, uh):
    items = [(u, units[u]["w"], units[u]["h"]) for u in idxs if units[u]["w"] > 0]
    rows = rows_width_aware(items, uw)
    if rows is None:
        return False, [], []
    rows.sort(key=lambda r: -r["h"])
    if sum(r["h"] for r in rows) > uh + 1e-9:
        return False, rows, []
    pl, y = [], 0.0
    for r in rows:
        x = 0.0
        for u in r["units"]:
            w, h = units[u]["w"], units[u]["h"]
            pl.append((u, x, y, w, h))
            x += w
        y += r["h"]
    return True, rows, pl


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

    # ---------------- 排序 ----------------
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
            order = []
            for b in chain(s):
                us = [u for u in range(len(self.units)) if unit_board[u] == b]
                order.extend(fied(us))
            res["chain_%s" % s] = order
        d = self.W.sum(axis=1)
        d[d == 0] = 1e-9
        dm = 1.0 / np.sqrt(d)
        L = np.eye(len(self.W)) - (dm[:, None] * self.W * dm[None, :])
        _, vecs = np.linalg.eigh(L)
        res["fiedler"] = list(np.argsort(vecs[:, 1]))
        res["orig"] = list(range(len(self.units)))
        return res

    # ---------------- 行分解 ----------------
    @staticmethod
    def make_rows(order, units, uw, uh):
        """next-fit 切行：按序累加，超宽换行，超高换板（这里只管行）。"""
        rows, cur, cw, ch = [], [], 0.0, 0.0
        for u in order:
            w, h = units[u]["w"], units[u]["h"]
            if w <= 0:
                continue
            if w > uw + 1e-9:
                return None
            if cur and cw + w > uw + 1e-9:
                rows.append({"units": cur, "w": cw, "h": ch})
                cur, cw, ch = [], 0.0, 0.0
            cur.append(u)
            cw += w
            ch = max(ch, h)
        if cur:
            rows.append({"units": cur, "w": cw, "h": ch})
        for r in rows:
            if r["h"] > uh + 1e-9:
                return None
        return rows

    # ---------------- 行序上的接缝 ----------------
    def row_cut_profile(self, rows):
        """返回 cut[j] = 在第 j 行之前切一刀时的跨板网数（j=1..len(rows)-1）"""
        idx2row = {}
        for ri, r in enumerate(rows):
            for u in r["units"]:
                idx2row[u] = ri
        R = len(rows)
        cnt = np.zeros(R + 1, dtype=np.int32)
        for us in self.hedges:
            rs = [idx2row[u] for u in us if u in idx2row]
            if len(rs) < 2:
                continue
            lo, hi = min(rs), max(rs)
            cnt[lo + 1:hi + 1] += 1
        return cnt

    # ---------------- 行序列切板 DP ----------------
    @staticmethod
    def dp_rows(rows, k, uh, cut, T):
        R = len(rows)
        ph = np.concatenate([[0.0], np.cumsum([r["h"] for r in rows])])
        INF = float("inf")
        dp = np.full((k + 1, R + 1), INF)
        bk = np.full((k + 1, R + 1), -1, dtype=np.int32)
        dp[0][0] = 0.0
        for j in range(1, k + 1):
            last = (j == k)
            for p in range(1, R + 1):
                if last and p != R:
                    continue
                c = 0.0 if p == R else float(cut[p])
                if c > T:
                    continue
                best, arg = INF, -1
                q = p - 1
                while q >= 0:
                    if ph[p] - ph[q] > uh + 1e-9:
                        break
                    v = dp[j - 1][q]
                    if v < INF and v + c < best:
                        best, arg = v + c, q
                    q -= 1
                dp[j][p] = best
                bk[j][p] = arg
        if dp[k][R] >= INF:
            return None
        segs, p = [], R
        for j in range(k, 0, -1):
            q = int(bk[j][p])
            if q < 0:
                return None
            segs.append((q, p))
            p = q
        segs.reverse()
        return segs

    # ---------------- 由行落成坐标 ----------------
    def place_rows(self, rows, seg):
        """把 rows[seg[0]:seg[1]] 落成坐标，返回 (ok, placements, used_h, used_w)"""
        placements = []
        y = 0.0
        for ri in range(seg[0], seg[1]):
            r = rows[ri]
            x = 0.0
            for u in r["units"]:
                w, h = self.units[u]["w"], self.units[u]["h"]
                placements.append((u, x, y, w, h))
                x += w
            y += r["h"]
        if y > UH + 1e-6:
            return False, [], y, 0
        mw = max((p[1] + p[3] for p in placements), default=0.0)
        return True, placements, y, mw


def verify_placements(pl, uw, uh):
    for i in range(len(pl)):
        u1, x1, y1, w1, h1 = pl[i]
        if x1 < -1e-6 or y1 < -1e-6 or x1 + w1 > uw + 1e-6 or y1 + h1 > uh + 1e-6:
            return False, "越界 u=%d" % u1
        for j in range(i + 1, len(pl)):
            u2, x2, y2, w2, h2 = pl[j]
            if x1 < x2 + w2 - 1e-6 and x2 < x1 + w1 - 1e-6 and \
               y1 < y2 + h2 - 1e-6 and y2 < y1 + h1 - 1e-6:
                return False, "重叠 u=%d u=%d" % (u1, u2)
    return True, ""


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))
    M = Model(m, g, lg)

    out("=" * 112)
    out("B04 规划 v4   行分解 + 行序切板   单接缝 <= %d 信号网" % SEAM_CAP)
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
    out("")

    ords = M.orders()
    out("  行分解：")
    rowsets = {}
    for name, o in ords.items():
        rows = M.make_rows(o, M.units, UW, UH)
        if not rows:
            out("    %-20s 失败" % name)
            continue
        hsum = sum(r["h"] for r in rows)
        used = sum(M.units[u]["area"] for r in rows for u in r["units"])
        rowsets[name] = rows
        out("    %-20s %3d 行  总高 %7.1f  需 %4.2f 板  行内填充 %.1f%%"
            % (name, len(rows), hsum, hsum / UH, 100 * used / (UW * hsum)))

    out("")
    out("%-3s %-20s %6s %8s %7s %7s %7s %s"
        % ("板数", "排序", "最大刀", "接缝和", "最满", "最空", "装箱", "判定"))
    out("-" * 100)

    best = None
    for k in range(7, 14):
        per = None
        for name, rows in rowsets.items():
            cut = M.row_cut_profile(rows)
            segs = M.dp_rows(rows, k, UH, cut, SEAM_CAP)
            if not segs:
                continue
            seams = []
            okall = True
            fills = []
            for i, sg in enumerate(segs):
                ok, pl, uh_used, mw = M.place_rows(rows, sg)
                if not ok:
                    okall = False
                    break
                vok, why = verify_placements(pl, UW, UH)
                if not vok:
                    okall = False
                    break
                a = sum(w * h for _, _, _, w, h in pl)
                fills.append((a, uh_used * UW))
                if i < len(segs) - 1:
                    seams.append(int(cut[sg[1]]))
            if not okall:
                continue
            if max(seams, default=0) > SEAM_CAP:
                continue
            ratio = [a / area if area > 0 else 0 for a, area in fills]
            cand = ((max(seams, default=0), max(ratio) - min(ratio)),
                    name, rows, segs, seams, fills)
            if per is None or cand[0] < per[0]:
                per = cand
        if per:
            sc, name, rows, segs, seams, fills = per
            mx = max(a for a, _ in fills)
            mn = min(a for a, _ in fills)
            out("%-3d %-20s %6d %8d %6.1f%% %6.1f%% %7s %s"
                % (k, name, sc[0], sum(seams), 100 * mx / CAP, 100 * mn / CAP,
                   "全通过", "可行"))
            if best is None:
                best = per
        else:
            out("%-3d %-20s %6s %8s %7s %7s %7s %s"
                % (k, "-", "-", "-", "-", "-", "失败", "不可行"))

    if not best:
        out("\n!! 无可行解")
        return 1

    sc, name, rows, segs, seams, fills = best
    k = len(segs)
    pos = {}
    for bi, sg in enumerate(segs):
        for ri in range(sg[0], sg[1]):
            for u in rows[ri]["units"]:
                pos[u] = bi
    # 无正面占位的单元（背面散件）跟着它耦合最强的板走
    for u, un in enumerate(M.units):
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
    out("【结果】%d 板   排序=%s   最大单刀接缝 %d / %d"
        % (k, name, max(seams), SEAM_CAP))
    out("=" * 112)
    out("%-4s %4s %5s %6s %9s %7s %7s | %6s %6s %6s %6s"
        % ("板", "IC", "LED组", "散件", "正面面积", "行高", "行利用", "向上", "向下", "外连", "余量"))

    boards_out = []
    for i, sg in enumerate(segs):
        ok, pl, uh_used, mw = M.place_rows(rows, sg)
        vok, why = verify_placements(pl, UW, UH)
        nic = sum(1 for u, *_ in pl if M.units[u]["kind"] == "IC")
        nled = sum(1 for u, *_ in pl if M.units[u]["kind"] == "LEDG")
        nsf = sum(1 for u, *_ in pl if M.units[u]["kind"] in ("Q", "R", "LED"))
        a = sum(w * h for _, _, _, w, h in pl)
        util = a / (mw * uh_used) if mw and uh_used else 0
        out("%-4d %4d %5d %6d %8.3fM %7.0f %6.1f%% | %6d %6d %6d %6d"
            % (i + 1, nic, nled, nsf, a / 1e6, uh_used, 100 * util,
               up[i], dn[i], ext[i], SEAM_CAP - max(up[i], dn[i])))
        if not vok:
            out("   !! 校验失败: %s" % why)
        boards_out.append({
            "board": i + 1, "ic": nic, "ledg": nled, "spare": nsf,
            "area": a, "area_frac": a / CAP, "row_h": uh_used,
            "row_util": util, "up": up[i], "dn": dn[i], "ext": ext[i],
            "units": [int(u) for u, *_ in pl],
            "refs": [M.units[u]["ref"] for u, *_ in pl],
            "place": [{"u": int(u), "x": round(x, 1), "y": round(y, 1),
                       "w": round(w, 1), "h": round(h, 1)}
                      for u, x, y, w, h in pl],
        })

    out("")
    out("  各刀接缝: %s" % seams)
    out("  最大单刀 %d / %d    全体跨板引脚 %d" % (max(seams), SEAM_CAP, sum(seams)))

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
