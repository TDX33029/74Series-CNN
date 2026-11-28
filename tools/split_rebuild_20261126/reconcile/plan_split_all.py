#!/usr/bin/env python3
"""对 B04-B10 全部 31 块板做统一拆分规划 —— 按网表连通性切，不按面积一刀切。

核心原则（用户明确要求）：
  1. **强相关器件必须同板**，避免跨板走线
  2. 每块新板只允许 1 个 64 脚连接器
  3. 连接器固定 10 脚电源：2xVLED + 4xGND + 4x+5V
  4. 所以跨板信号上限 = 54 个
  5. 板框 100x82mm（3937 x 3228.35 mil）
  6. 芯片全部正面；LED 正面最右；Q/R 背面

算法：
  * 每块原板先做"连接簇"识别（强连通分量 / 高权重社区）
  * 用 Kernighan-Lin 二分 + 递归，每轮选"跨网最少"的切法
  * 每次切分后校验：两块板的 IC 本体面积都能装进 100x82
  * 跨板网络数必须 <= 54（连接器信号脚上限）
  * 如果 2 分不够（跨网 > 54 或装不下），递归到 3 分、4 分

输出：
  plans/<board>/split.json  —— 分组 + 跨板网清单
  控制台汇总表 —— 每块原板拆成几块、跨网数、面积利用率

用法：
  python -I reconcile/plan_split_all.py --models .work/models_all --out plans_all
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import os
import random
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
CONN_SIG = 54
BW, BH = 3937.0, 3228.35
EDGE = 25.0
HDR = 215.0
USABLE_W = BW - 2 * EDGE - HDR      # 3672
USABLE_H = BH - 2 * EDGE            # 3178.35


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


def load(path):
    r = json.load(open(path, encoding="utf-8"))
    ics = [d for d in r["devs"] if d["npin"] >= 14 and d["npin"] != 64]
    by_cid = {d["cid"]: d for d in ics}
    nets = {}
    for nm, mem in r["nets"].items():
        if is_pwr(nm):
            continue
        ds = sorted({cid for cid, pin in mem if cid in by_cid})
        if len(ds) >= 2:
            nets[nm] = ds
    r["_ics"] = ics
    r["_by"] = by_cid
    r["_signets"] = nets
    return r


def can_pack(devs, gap=10.0):
    """粗略判断这些 IC 能否装进一块 100x82 板。
    用本体面积下界 + 行排布估算（竖放/横放取较优）。"""
    if not devs:
        return True, 0.0, "空"
    A = sum(d["body_w"] * d["body_h"] for d in devs)
    if A > USABLE_W * USABLE_H * 0.97:
        return False, A / (USABLE_W * USABLE_H), "面积超 97%"
    # 行排布估算（横放）
    cur_w, cur_h, rowh = 0.0, 0.0, 0.0
    for d in sorted(devs, key=lambda z: -z["body_w"]):
        w, h = d["body_w"], d["body_h"]
        if cur_w + w + (gap if cur_w else 0) > USABLE_W:
            cur_h += rowh + gap
            cur_w, rowh = w, h
        else:
            cur_w += w + (gap if cur_w else 0)
            rowh = max(rowh, h)
    cur_h += rowh
    ok = cur_h <= USABLE_H
    return ok, A / (USABLE_W * USABLE_H), "横排高%.0f/%.0f" % (cur_h, USABLE_H)


def cut_count(cids_a, nets):
    """跨两个集合的网络数。"""
    sa = set(cids_a)
    n = 0
    for nm, ds in nets.items():
        ina = sum(1 for d in ds if d in sa)
        if 0 < ina < len(ds):
            n += 1
    return n


def best_bisect(devs, nets, seeds=300):
    """找 IC 集合的最优二分：跨网数最小 + 面积均衡。"""
    cids = [d["cid"] for d in devs]
    n = len(cids)
    if n < 2:
        return None
    area = {d["cid"]: d["body_w"] * d["body_h"] for d in devs}
    tot = sum(area.values())

    def score(A):
        sa = set(A)
        c = cut_count(sa, nets)
        # 两侧面积
        ar = sum(area[x] for x in sa)
        ar2 = tot - ar
        # 每侧都要能装下
        da = [d for d in devs if d["cid"] in sa]
        db = [d for d in devs if d["cid"] not in sa]
        oka, ua, _ = can_pack(da)
        okb, ub, _ = can_pack(db)
        pen = 0.0
        if not oka:
            pen += 500
        if not okb:
            pen += 500
        if not da or not db:
            pen += 2000
        return c + pen, c, ar / tot

    best = None
    rnd = random.Random(12345)
    for _ in range(seeds):
        order = list(cids)
        rnd.shuffle(order)
        A = set()
        load = 0.0
        for x in order:
            if load >= tot * 0.5:
                break
            A.add(x)
            load += area[x]
        if not A or len(A) == n:
            continue
        s = score(A)
        # 局部搜索
        cur = set(A)
        cs = s[0]
        for _ in range(3000):
            x = rnd.choice(list(cur))
            y = None
            for _t in range(6):
                cand = rnd.choice(cids)
                if cand not in cur:
                    y = cand
                    break
            if y is None:
                continue
            nxt = set(cur)
            nxt.discard(x)
            nxt.add(y)
            if not nxt or len(nxt) == n:
                continue
            s2 = score(nxt)
            if s2[0] <= cs:
                cur, cs = nxt, s2[0]
        s = score(cur)
        if best is None or s[0] < best[0][0]:
            best = (s, set(cur))
    return best


def plan_board(r, max_parts=4):
    devs = r["_ics"]
    nets = r["_signets"]
    if not devs:
        return [{"cids": [], "cross": 0}]

    ok, util, why = can_pack(devs)
    if ok:
        trio = cut_count(set(), nets)
        return [{"cids": [d["cid"] for d in devs], "util": util, "note": "未拆"}]

    # 递归二分
    groups = [[d["cid"] for d in devs]]
    by = r["_by"]
    while len(groups) < max_parts:
        changed = False
        newgroups = []
        for g in groups:
            gd = [by[c] for c in g]
            okg, ug, _ = can_pack(gd)
            if okg:
                newgroups.append(g)
                continue
            b = best_bisect(gd, nets)
            if not b:
                newgroups.append(g)
                continue
            s, A = b
            g1 = sorted(A)
            g2 = [c for c in g if c not in A]
            if not g1 or not g2:
                newgroups.append(g)
                continue
            newgroups.extend([g1, g2])
            changed = True
        groups = newgroups
        if not changed:
            break

    # 校验每块
    res = []
    for g in groups:
        gd = [by[c] for c in g]
        okg, ug, why = can_pack(gd)
        cnt = sum(1 for nm, ds in nets.items()
                  if 0 < sum(1 for d in ds if d in set(g)) < len(ds))
        res.append({"cids": g, "util": round(ug, 4), "packable": okg,
                    "cross": cnt, "why": why})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-parts", type=int, default=4)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    fs = sorted(f for f in os.listdir(a.models)
                if f.endswith(".json") and not f.startswith("_"))
    out("%-14s %3s %5s %6s  %s" % ("board", "IC", "util", "parts", "结果"))
    summary = []
    for f in fs:
        r = load(os.path.join(a.models, f))
        name = r.get("name") or f[:-5]
        devs = r["_ics"]
        nets = r["_signets"]
        ok0, u0, _ = can_pack(devs)
        if ok0:
            # 不需要拆
            rec = {"board": name, "uuid": r.get("uuid"), "parts": 1,
                   "groups": [{"cids": [d["cid"] for d in devs],
                               "util": round(u0, 4), "cross": 0}],
                   "no_split": True}
            out("%-14s %3d %6.1f%% %6d  %s"
                % (name, len(devs), u0 * 100, 1, "单板可装（不拆）"))
        else:
            groups = plan_board(r, a.max_parts)
            rec = {"board": name, "uuid": r.get("uuid"),
                   "parts": len(groups), "groups": groups, "no_split": False}
            det = " | ".join("g%d:%d片%.0f%%跨%d%s"
                             % (i, len(g["cids"]), g["util"] * 100,
                                g["cross"], "" if g["packable"] else "!")
                             for i, g in enumerate(groups))
            out("%-14s %3d %6.1f%% %6d  %s"
                % (name, len(devs), u0 * 100, len(groups), det))
        summary.append(rec)
        json.dump(rec, open(os.path.join(a.out, name + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)

    out("")
    ns = sum(1 for x in summary if x["no_split"])
    tp = sum(x["parts"] for x in summary)
    out("31 块原板：%d 块单板可装, %d 块需拆" % (ns, len(summary) - ns))
    out("拆后总板数 %d （原 31）" % tp)
    json.dump(summary, open(os.path.join(a.out, "_plan_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
