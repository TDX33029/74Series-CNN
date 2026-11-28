#!/usr/bin/env python3
"""B04 组 9 板最终方案（链式 2×30 SMD · 六层全信号层）。

依据（已逐项实测）：
  * 面积下界：161 片 IC 焊盘包络总宽 24537 mil = 6.68 板宽 → 7 板理论上够，
    但 DP 在 k=7 时宽度无解（必有板 >100%）。k=8 接缝 51 脚（超 50）。
    **k=9 接缝 43 脚，单接缝 50 脚容量，宽度最大 97% —— 唯一同时满足的解。**
  * 六层全部信号层，每层铺铜 GND/+5V 交替，孤岛过孔互联。
  * 每板上下各一组 YXY-PZ2.54-2X30PIN-SMT（排针+排母），单连接器 50 信号脚。
  * 链尾第 9 位保留原始 2×32 通孔连接器做模块间互联。

产出 `.work/auth/B04_final9.json`：
  boards[]  每板：IC + 随行 LED/Q/R、宽度、上下连接器脚位映射
  seams[]   每个接缝：完整网表
  external[] 必须引到链尾 2×32 的网（与非 B04 模块共享的网）
"""
from __future__ import annotations

import collections
import importlib.util
import json
import math
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("a5", os.path.join(ROOT, "reconcile", "alloc_auth5.py"))
a5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a5)

MM = a5.MM
UW = a5.UW
UH = a5.UH
PWR = a5.PWR
K = 9

CONN_PINS = 60
BAND = 7.4
UH_NEW = (82.0 - 2 * BAND) * MM
CONN_PWR = {1: "GND", 2: "GND", 3: "GND", 4: "GND",
            5: "+5V", 6: "+5V", 7: "+5V", 8: "+5V",
            9: "+VLED", 10: "+VLED"}
SIG_PER_CONN = CONN_PINS - len(CONN_PWR)     # 50
GAP = 20.0
LED_W, LED_H, LED_GAP = 197.0, 79.0, 20.0


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def pad_of(fp):
    m = re.search(r"L([\d.]+)-W([\d.]+)", fp or "")
    if m:
        L, W = float(m.group(1)), float(m.group(2))
        ls = re.search(r"LS([\d.]+)", fp or "")
        LS = float(ls.group(1)) if ls else W
        return L * MM, LS * MM
    if (fp or "").startswith("R0402"):
        return 80.0, 45.0
    if (fp or "").startswith("SOT-23"):
        return 138.0, 94.0
    if (fp or "").startswith("LED-TH"):
        return LED_W, LED_H
    return 200.0, 100.0


def main():
    p = a5.load()
    n = p.n
    pad = [pad_of(p.dev[gi]["fp"]) for gi in p.ics]
    led = p.led

    nets = {nm: frozenset(cs) for nm, (cs, hc) in p.hedge.items()}
    netlist = list(nets.values())

    # ---------- 宽度 ----------
    def width_of(members):
        if not members:
            return 0.0
        items = []
        for i in members:
            w, h = pad[i]
            cw, ch = (h, w) if h <= w else (w, h)
            items.append((ch, cw))
        items.sort(key=lambda z: -z[0])
        cols = []
        for ch, cw in items:
            for c in cols:
                if c[0] + GAP + ch <= UH_NEW + 1e-9:
                    c[0] += GAP + ch
                    c[1] = max(c[1], cw)
                    break
            else:
                cols.append([ch, cw])
        tw = sum(c[1] for c in cols) + GAP * (len(cols) - 1)
        nl = sum(led[i] for i in members)
        if nl:
            per = max(1, int((UH_NEW + LED_GAP) // (LED_H + LED_GAP)))
            tw += GAP + math.ceil(nl / per) * (LED_W + LED_GAP)
        return tw

    # ---------- 低割序列 ----------
    adjw = [collections.Counter() for _ in range(n)]
    for cs in netlist:
        lst = list(cs)
        if len(lst) < 2:
            continue
        w = 1.0 / (len(lst) ** 1.5)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                adjw[lst[i]][lst[j]] += w
                adjw[lst[j]][lst[i]] += w
    deg = [sum(adjw[i].values()) for i in range(n)]

    def greedy(start):
        order, seen = [start], {start}
        while len(order) < n:
            cand = [c for c in range(n) if c not in seen]
            cand.sort(key=lambda c: (-sum(adjw[c][x] for x in seen), -deg[c]))
            order.append(cand[0])
            seen.add(cand[0])
        return order

    def prefix_cuts(order):
        pos = [0] * n
        for i, c in enumerate(order):
            pos[c] = i
        d = [0] * (n + 1)
        for cs in netlist:
            if len(cs) < 2:
                continue
            lo = min(pos[c] for c in cs)
            hi = max(pos[c] for c in cs)
            if hi > lo:
                d[lo] += 1
                d[hi] -= 1
        cuts = [0] * (n + 1)
        cur = 0
        for i in range(n):
            cur += d[i]
            cuts[i + 1] = cur
        return cuts

    def soft(order):
        c = prefix_cuts(order)
        return sum(math.exp(x / 40.0) for x in c[1:-1])

    rnd = random.Random(20261128)
    best_o, best_c = None, None
    for s in range(min(n, 60)):
        o = greedy(s)
        c = soft(o)
        if best_c is None or c < best_c:
            best_o, best_c = o, c
    o = best_o[:]
    cur = best_c
    for _ in range(14000):
        if rnd.random() < 0.6:
            i = rnd.randrange(n)
            j = min(n - 1, max(0, i + rnd.randint(-6, 6)))
            if i == j:
                continue
            o2 = o[:]
            o2[i], o2[j] = o2[j], o2[i]
        else:
            i, j = rnd.randrange(n), rnd.randrange(n)
            if i == j:
                continue
            o2 = o[:]
            v = o2.pop(i)
            o2.insert(j, v)
        c2 = soft(o2)
        if c2 <= cur:
            o, cur = o2, c2
    order = o
    cuts = prefix_cuts(order)

    # ---------- DP 切 9 块 ----------
    wcache = {}

    def wseg(i, j):
        if (i, j) not in wcache:
            wcache[(i, j)] = width_of(order[i:j])
        return wcache[(i, j)]

    INF = 10 ** 9
    dp = [[(INF, INF)] * (n + 1) for _ in range(K + 1)]
    par = [[None] * (n + 1) for _ in range(K + 1)]
    dp[0][0] = (0, 0)
    for b in range(1, K + 1):
        for j in range(1, n + 1):
            for i in range(b - 1, j):
                if dp[b - 1][i][0] >= INF:
                    continue
                if wseg(i, j) > UW:
                    continue
                seam = cuts[i] if i > 0 else 0
                # 均衡：宽度低于 60% 的板罚分，避免切出碎片
                wv = wseg(i, j)
                frag = max(0.0, UW * 0.80 - wv) / UW * 2500
                m = max(dp[b - 1][i][0], seam)
                s = dp[b - 1][i][1] + seam + int(frag)
                if (m, s) < dp[b][j]:
                    dp[b][j] = (m, s)
                    par[b][j] = i
    if dp[K][n][0] >= INF:
        out("!! k=%d 无解" % K)
        return 1
    bounds = []
    j, b = n, K
    while b > 0:
        i = par[b][j]
        bounds.append((i, j))
        j, b = i, b - 1
    bounds.reverse()

    # ---------- 器件归属（无源件跟 IC） ----------
    own = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_model.json"),
                         encoding="utf-8"))["owner"]
    ics = p.ics
    ic2c = {g: i for i, g in enumerate(ics)}
    for g, d in enumerate(p.dev):
        if d["kind"] != "IC" and own[g] < 0 and d["kind"] in ("R", "Q", "LED"):
            for gi in ics:
                if p.dev[gi]["board"] == d["board"]:
                    own[g] = gi
                    break
    cell_of = {}
    for g, d in enumerate(p.dev):
        if d["kind"] == "IC":
            cell_of[g] = ic2c[g]
        elif own[g] >= 0:
            cell_of[g] = ic2c[own[g]]

    # ---------- 组装 ----------
    out("")
    out("=" * 106)
    out("B04 组最终方案 · %d 张板（链式 2×30 SMD，六层全信号层）" % K)
    out("=" * 106)
    out("  接缝最大割 %d / %d 信号脚   宽度最大 %.0f%%"
        % (dp[K][n][0], SIG_PER_CONN, 100 * max(wseg(i, j) for i, j in bounds) / UW))
    out("")

    boards = []
    for bi, (i, j) in enumerate(bounds):
        members = order[i:j]
        mset = set(members)
        devs = [g for g, d in enumerate(p.dev)
                if d["kind"] != "CONN" and cell_of.get(g) in mset]
        # 本板两侧接缝网
        # 上行 = 位置 i 处的割（i>0）
        up_nets = set()
        dn_nets = set()
        if i > 0:
            left = set(order[:i])
            for nm, cs in nets.items():
                if (cs & left) and (cs - left):
                    up_nets.add(nm)
        if j < n:
            left = set(order[:j])
            for nm, cs in nets.items():
                if (cs & left) and (cs - left):
                    dn_nets.add(nm)

        upmap = dict(CONN_PWR)
        for t, nm in enumerate(sorted(up_nets)):
            upmap[11 + t] = nm
        dnmap = dict(CONN_PWR)
        for t, nm in enumerate(sorted(dn_nets)):
            dnmap[11 + t] = nm

        srcs = collections.Counter(p.dev[g]["board"] for g in devs)
        w = wseg(i, j)
        boards.append({
            "board": bi + 1,
            "n_ic": len(members),
            "width_mil": round(w, 1),
            "width_pct": round(100 * w / UW, 1),
            "members": members,
            "devices": [{
                "uid": p.dev[g]["uid"], "ref": p.dev[g]["ref"],
                "kind": p.dev[g]["kind"], "name": p.dev[g]["name"],
                "fp": p.dev[g]["fp"], "npin": p.dev[g]["npin"],
                "dev": p.dev[g]["dev"], "src": p.dev[g]["board"],
            } for g in devs],
            "up_nets": sorted(up_nets),
            "dn_nets": sorted(dn_nets),
            "up_pinmap": {str(k2): v for k2, v in sorted(upmap.items())},
            "dn_pinmap": {str(k2): v for k2, v in sorted(dnmap.items())},
            "src_mix": dict(srcs),
            "last": bi == K - 1,
        })

    # ---------- 外部网（需引到链尾 2×32）----------
    # 判定：网名不含本组内部前缀（/B04_ 或 B04 组内出现多次的纯名），
    # 保守做法：用原始 6 板连接器上的网，去掉"只在本组内被多处使用且非全局名"的。
    bp_nets = set()
    for nm, (cs, hc) in p.hedge.items():
        if hc:
            bp_nets.add(nm)
    prefixed = {nm for nm in bp_nets if nm.startswith("/B04_")}
    plain = bp_nets - prefixed
    # 全局名（跨模块）：不含 / 的纯名，且不是内部自动名
    ext = sorted(nm for nm in plain if "/" not in nm)
    out("-" * 106)
    out("每板明细")
    out("-" * 106)
    out("  %-3s %4s %5s %5s %7s %8s %8s  %s"
        % ("板", "IC", "LED", "Q/R", "宽%", "上行网", "下行网", "器件来源"))
    for b in boards:
        nled = sum(1 for d in b["devices"] if d["kind"] == "LED")
        nqr = sum(1 for d in b["devices"] if d["kind"] in ("Q", "R"))
        out("  %-3d %4d %5d %5d %6.0f%% %8d %8d  %s"
            % (b["board"], b["n_ic"], nled, nqr, b["width_pct"],
               len(b["up_nets"]), len(b["dn_nets"]),
               " ".join("%s×%d" % (s.replace("B04-", "").replace("_CONV1", ""), c)
                        for s, c in sorted(b["src_mix"].items()))))

    out("")
    out("-" * 106)
    out("链尾 2×32 模块间互联")
    out("-" * 106)
    out("  原始 6 板连接器上的网共 %d 个" % len(bp_nets))
    out("    带 /B04_ 前缀（组内私有）: %d" % len(prefixed))
    out("    纯名（疑似跨模块）        : %d -> %s" % (len(ext), ext[:60]))

    rec = {
        "group": "B04", "parts": K,
        "scheme": "chain-2x30-smd-6layer-allsignal",
        "connector": {"device": "YXY-PZ2.54-2X30PIN-SMT",
                      "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
                      "pins": CONN_PINS, "body_mm": 7.4, "length_mm": 30 * 2.54,
                      "pwr_pins": len(CONN_PWR), "sig_per_conn": SIG_PER_CONN},
        "tail_connector": {"footprint": "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2",
                           "pins": 64, "sig": 54},
        "band_mm": BAND, "usable_h_mil": round(UH_NEW, 1),
        "stackup": "6 signal layers, alternate GND/+5V pour per layer, island via stitching",
        "placement_basis": "pad-envelope (LS)",
        "max_seam": dp[K][n][0], "max_width_pct": round(100 * max(b["width_mil"] for b in boards) / UW, 1),
        "order": order, "boards": boards,
        "seams": [{"seam": t + 1, "n": cuts[bounds[t][1]],
                   "nets": sorted(boards[t]["dn_nets"])} for t in range(K - 1)],
        "external_nets": ext,
        "external_count": len(ext),
    }
    pth = os.path.join(ROOT, ".work", "auth", "B04_final9.json")
    json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
