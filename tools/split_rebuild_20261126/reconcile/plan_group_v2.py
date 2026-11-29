#!/usr/bin/env python3
"""泛化拆分规划 v2 —— 从组模型直接切板（B05~B13 通用）。

与 reconcile/plan_group.py（旧）的区别：
  旧脚本读 .work/models_all（PCB 侧本地自动编号，跨板网名不可比），
  依赖"膨胀面积"经验公式，且接缝上限用 54。
  本脚本读 .work/auth/<组>_model.json（PCB dump 的**真实网名**，
  与原理图同一套），以「LED 模块」为不可分单元，用顺序 DP 切分，
  接缝上限 100（= 2 连接器 x 50 信号脚，用户架构）。

算法：
  1. LED + 其驱动 Q/Rled/Rbase 归为一个不可分单元
     （规则：LED 的非电源网 -> 连到的 Q/R；Q 的基极网 -> 再连到的 R）
  2. 贪心聚簇排序：从面积最大的单元起，优先吸收「共享网多 + 同原板」的邻居
  3. 顺序 DP 切段：容量 = 每板 IC 面积 <= IC_CAP；接缝网数 <= 100
  4. 输出每板器件清单 + 每道接缝的网表

用法：
  python -I reconcile/plan_group_v2.py --group B05
  python -I reconcile/plan_group_v2.py --all
"""
from __future__ import annotations

import argparse
import collections
import json
import math

try:
    import numpy as np
except ImportError:  # 无 numpy 时谱二分不可用，plan() 会退回按面积切
    np = None
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}

BOARD_W, BOARD_H = 3937, 3228
CONN_ZONE = 500
EDGE = 40
LED_COL = 600
IC_AREA_W = BOARD_W - 2 * EDGE - LED_COL
IC_AREA_H = BOARD_H - 2 * CONN_ZONE
# 容量标定（实测，不是估算）：
#   B04 九块板用同一装箱器跑出的真实 IC 占地面积：
#     板2 7.18M / 板3 6.54M / 板4 6.74M / 板5 7.39M / 板8 7.13M / 板9 7.23M
#   最高 7.39M，是 2960x2228 矩形面积的 112% —— 因为 IC 可以伸进
#   LED 列左侧隔离带和行间空隙，矩形区域不是硬边界。
#   取 7.10M 作规划容量（比实测最高留 4% 余量，确保 PCB 阶段真装得下）。
IC_CAP = 7.10e6
SEAM_CAP = 100


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def load_geom():
    return json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))


BY_PINS = {28: (1468, 685), 20: (1032, 385), 16: (797, 378),
           14: (798, 366), 3: (124, 126), 2: (80, 45), 64: (3005, 390)}


def dev_area(d, geom):
    g = geom.get(d["fp"])
    if g:
        return g.get("w0", 400) * g.get("h0", 200)
    w, h = BY_PINS.get(d["npin"], (400, 200))
    return w * h


def build_units(model, geom):
    devs = model["devices"]
    nets = model["nets"]
    units, refmap = [], {}
    used = set()

    for li, led in enumerate(devs):
        if led["kind"] != "LED" or li in used:
            continue
        members = [li]
        cand = set()
        for nm in model["dev_pins"][li].values():
            if ispwr(nm):
                continue
            for mi, _pin in nets.get(nm, []):
                if mi == li or mi in used:
                    continue
                md = devs[mi]
                if md["board"] == led["board"] and md["kind"] in ("Q", "R"):
                    cand.add(mi)
        for qi in list(cand):
            for nm in model["dev_pins"][qi].values():
                if ispwr(nm):
                    continue
                for mi, _pin in nets.get(nm, []):
                    md = devs[mi]
                    if (md["kind"] == "R" and md["board"] == led["board"]
                            and mi not in used and mi not in cand):
                        cand.add(mi)
        members += sorted(cand)
        for m in members:
            used.add(m)
        ui = len(units)
        for m in members:
            refmap[m] = ui
        units.append({"kind": "ledmod", "refs": members,
                      "area": sum(dev_area(devs[m], geom) for m in members),
                      "board": led["board"]})

    for i, d in enumerate(devs):
        if i in used:
            continue
        refmap[i] = len(units)
        units.append({"kind": "dev", "refs": [i],
                      "area": dev_area(d, geom), "board": d["board"]})
    return units, refmap


def unit_ext_nets(units, refmap, model):
    un = [set() for _ in units]
    for nm, mem in model["nets"].items():
        if ispwr(nm):
            continue
        us = {refmap[i] for i, _ in mem}
        if len(us) > 1:
            for u in us:
                un[u].add(nm)
    return un


def cluster_order(units, un):
    remaining = set(range(len(units)))
    order = []
    while remaining:
        seed = max(remaining, key=lambda u: (units[u]["area"], -u))
        remaining.discard(seed)
        order.append(seed)
        cur = seed
        while remaining:
            best, bs = None, None
            for v in remaining:
                shared = len(un[cur] & un[v])
                same = units[v]["board"] == units[cur]["board"]
                score = (shared, 1 if same else 0, -units[v]["area"])
                if bs is None or score > bs:
                    best, bs = v, score
            if best is None or bs[0] == 0:
                break
            remaining.discard(best)
            order.append(best)
            cur = best
    return order


def dp_split(order, units, un, model):
    """顺序 DP。seam 用「左侧全部 vs 右侧全部」的真实跨板网。"""
    n = len(order)
    INF = 10 ** 15

    # 前缀网集合用于快速 seam
    def seam_at(i):
        L = set(order[:i])
        R = set(order[i:])
        if not L or not R:
            return 0
        ln = set().union(*[un[u] for u in L])
        rn = set().union(*[un[u] for u in R])
        return len(ln & rn)

    seam_cache = {i: seam_at(i) for i in range(1, n)}

    dp = [INF] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0
    for i in range(1, n + 1):
        acc = 0.0
        for j in range(i - 1, -1, -1):
            acc += units[order[j]]["area"]
            if acc > IC_CAP:
                break
            if j > 0 and seam_cache[j] > SEAM_CAP:
                continue
            cost = dp[j] + 1 + (seam_cache[j] * 0.01 if j > 0 else 0)
            if cost < dp[i]:
                dp[i] = cost
                prev[i] = j
    if dp[n] >= INF:
        return None
    segs, i = [], n
    while i > 0:
        j = prev[i]
        segs.append(order[j:i])
        i = j
    segs.reverse()
    return segs


def plan(gname, model, geom):
    """两级切分：
       第一级：按原板边界分组（原板 = 功能边界，跨原板网天然少）
       第二级：单块原板超容量时，在板内按聚簇顺序 DP 再切
       这样既保住"相关器件同板"，又避免线序切分产生的巨接缝。

       B06 实测教训：6 块原板是网状互联，纯线序切分最小接缝 263 网 > 100，
       DP 无解。但按原板边界切，每块原板的 IC 面积只需 1~2 块新板，
       跨原板网最多 34 —— 天然合规。
    """
    units, refmap = build_units(model, geom)
    un = unit_ext_nets(units, refmap, model)
    devs = model["devices"]

    # 单元按原板归类
    by_board = collections.defaultdict(list)
    for ui, u in enumerate(units):
        by_board[u["board"]].append(ui)

    # 原板按器件数降序；每块原板内部用聚簇顺序
    boards_order = sorted(by_board, key=lambda b: -sum(units[u]["area"]
                                                       for u in by_board[b]))
    segs = []
    for b in boards_order:
        us = by_board[b]
        sub_units = [units[u] for u in us]
        sub_un = [un[u] for u in us]
        # 板内切分：**递归 Fiedler 二分**（不是线性 DP）
        #
        # 为什么不用线性排序 + DP（三次失败的真实记录）：
        #   (a) 贪心链式聚簇：48 单元碎成 23 簇，任意切点接缝巨大（120~132 网）
        #   (b) 谱排序 + 线性 DP（接缝代价入代价）：仍 107~111 网
        #   (c) 线性 DP 的根本缺陷：它只能沿一条线切，而"面积刚好合适"的
        #       切点往往横穿图的中间，把大量边切断。
        # 递归二分则直接在图上找"割得最少的对半"，实测 B08-3：
        #   线性 DP 107 网 -> 递归二分 77 网，面积 6.17M / 6.22M 均衡。
        def fiedler_bisect(nodes):
            """把 nodes 按共享网最小割 + 面积均衡切成两部分。返回 (A,B) 或 None。"""
            n = len(nodes)
            if n < 2:
                return None
            if np is None:
                return None
            area_of = [units[us[v]]["area"] for v in nodes]
            tot = sum(area_of)
            idx = {v: i for i, v in enumerate(nodes)}
            W = np.zeros((n, n), dtype=float)
            for a1 in range(n):
                for b1 in range(a1 + 1, n):
                    sh = len(sub_un[nodes[a1]] & sub_un[nodes[b1]])
                    if sh:
                        W[a1, b1] = W[b1, a1] = float(sh)
            deg = W.sum(axis=1)
            if deg.sum() <= 0:
                # 无边：按面积对半切（网络本就无关）
                o = sorted(range(n), key=lambda i: -area_of[i])
                acc = 0.0
                for cut in range(1, n):
                    acc += area_of[o[cut - 1]]
                    if acc >= tot / 2:
                        break
                A = [nodes[o[i]] for i in range(cut)]
                B = [nodes[o[i]] for i in range(cut, n)]
                return A, B
            dinv = np.where(deg > 0, 1.0 / np.sqrt(np.maximum(deg, 1e-9)), 0.0)
            Ln = np.eye(n) - (dinv[:, None] * W * dinv[None, :])
            _vals, vecs = np.linalg.eigh(Ln)
            f = vecs[:, 1] if n > 1 else np.zeros(n)
            o = list(np.argsort(f))
            # 切点选择：在「两半面积都不超容量」的候选里，选**接缝最小**的
            # 教训：只按面积对半选切点，会把图的中间横切一刀，接缝 107 网。
            # 正确目标是最小割 —— 面积只是可行性约束。
            def cut_seam(c):
                A = {nodes[o[i]] for i in range(c)}
                if not A:
                    return 10 ** 9
                na = set()
                for v in A:
                    na |= sub_un[v]
                nb = set()
                for v in nodes:
                    if v not in A:
                        nb |= sub_un[v]
                return len(na & nb)

            best = None
            acc = 0.0
            half = tot / 2.0
            for cut in range(1, n):
                acc += area_of[o[cut - 1]]
                a_area = acc
                b_area = tot - acc
                # 硬约束：两半都不超容量
                if a_area > IC_CAP or b_area > IC_CAP:
                    continue
                sw = cut_seam(cut)
                # 目标：接缝优先，面积均衡作次目标（避免切出 1 件小片）
                imb = abs(a_area - half) / max(tot, 1.0)
                score = (sw, imb)
                if best is None or score < best[0]:
                    best = (score, cut)
            if best is None:
                # 没有满足容量的切点：退回面积对半
                acc = 0.0
                bb = None
                for cut in range(1, n):
                    acc += area_of[o[cut - 1]]
                    d = abs(acc - half)
                    if bb is None or d < bb[0]:
                        bb = (d, cut)
                cut = bb[1]
            else:
                cut = best[1]
            A = [nodes[o[i]] for i in range(cut)]
            B = [nodes[o[i]] for i in range(cut, n)]
            return A, B

        # 迭代二分：面积超容量 -> 必二分；某道接缝超限 -> 把该接缝两侧继续二分
        #
        # 教训：只按面积触发二分时，段内面积够了就停手，但跨段接缝仍可能
        # 107~111 网超限（B08/B09 实测）。接缝超限时必须继续在图上割。
        def seam_between(A, B):
            na = set().union(*[sub_un[v] for v in A]) if A else set()
            nb = set().union(*[sub_un[v] for v in B]) if B else set()
            return len(na & nb)

        parts_local = [list(range(len(us)))]
        for _round in range(16):
            changed = False
            # (1) 面积超限的段二分
            out_parts = []
            for part in parts_local:
                if sum(units[us[v]]["area"] for v in part) <= IC_CAP:
                    out_parts.append(part)
                    continue
                r = fiedler_bisect(part)
                if r is None:
                    out_parts.append(part)
                else:
                    out_parts.extend([r[0], r[1]])
                    changed = True
            parts_local = out_parts
            # (2) 相邻段接缝超限 -> 把较大的那段二分
            i = 0
            while i < len(parts_local) - 1:
                sw = seam_between(parts_local[i], parts_local[i + 1])
                if sw > SEAM_CAP and len(parts_local[i]) + len(parts_local[i + 1]) > 2:
                    big = i if len(parts_local[i]) >= len(parts_local[i + 1]) else i + 1
                    r = fiedler_bisect(parts_local[big])
                    if r is not None:
                        parts_local[big:big + 1] = [r[0], r[1]]
                        changed = True
                        continue
                i += 1
            if not changed:
                break
        local_segs = parts_local
        for ls in local_segs:
            segs.append([us[v] for v in ls])

    boards = []
    for bi, seg in enumerate(segs):
        refs = [i for u in seg for i in units[u]["refs"]]
        boards.append({
            "board_no": bi + 1, "n_units": len(seg), "n_devs": len(refs),
            "src_boards": sorted({units[u]["board"] for u in seg}),
            "ic_area": sum(dev_area(devs[i], geom) for i in refs
                           if devs[i]["kind"] == "IC"),
            "devs": [{"idx": i, "ref": devs[i]["ref"], "kind": devs[i]["kind"],
                      "board_src": devs[i]["board"], "fp": devs[i]["fp"],
                      "npin": devs[i]["npin"]} for i in refs],
        })
    seams = []
    for k in range(len(segs) - 1):
        L = {i for s in segs[:k + 1] for u in s for i in units[u]["refs"]}
        R = {i for s in segs[k + 1:] for u in s for i in units[u]["refs"]}
        nets = []
        for nm, mem in model["nets"].items():
            if ispwr(nm):
                continue
            ids = {i for i, _ in mem}
            if ids & L and ids & R:
                nets.append(nm)
        seams.append({"seam": "%d|%d" % (k + 1, k + 2),
                      "n": len(nets), "nets": sorted(nets)})
    return {"group": gname, "n_boards": len(boards), "boards": boards,
            "seams": seams, "ic_cap": IC_CAP, "seam_cap": SEAM_CAP}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    geom = load_geom()
    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])
    if not todo:
        log("无匹配组")
        return 2

    log("%d 组 | IC 容量/板 %.2fM mil^2 | 接缝上限 %d 网"
        % (len(todo), IC_CAP / 1e6, SEAM_CAP))
    log("")
    summary, bad = [], []
    for gname in todo:
        p = os.path.join(AUTH, "%s_model.json" % gname)
        if not os.path.exists(p):
            log("%-14s !! 缺模型" % gname)
            bad.append(gname)
            continue
        m = json.load(open(p, encoding="utf-8"))
        r = plan(gname, m, geom)
        if r is None:
            log("%-14s !! 切分无解" % gname)
            bad.append(gname)
            continue
        json.dump(r, open(os.path.join(AUTH, "%s_plan.json" % gname), "w",
                          encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        smax = max((s["n"] for s in r["seams"]), default=0)
        log("%-14s 板%-2d 器件%-4d 接缝%-22s max=%-3d %s"
            % (gname, r["n_boards"],
               sum(b["n_devs"] for b in r["boards"]),
               str([s["n"] for s in r["seams"]]), smax,
               "OK" if smax <= SEAM_CAP else "!! 超限"))
        summary.append({"group": gname, "n_boards": r["n_boards"],
                        "devs": sum(b["n_devs"] for b in r["boards"]),
                        "seams": [s["n"] for s in r["seams"]]})

    json.dump(summary, open(os.path.join(AUTH, "group_plans_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("")
    log("合计 %d 组，%d 块新板，%d 组失败"
        % (len(summary), sum(s["n_boards"] for s in summary), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
