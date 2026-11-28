#!/usr/bin/env python3
"""B04-B10 拆分规划（位运算加速版）。

判据（用户要求：强相关器件同板、避免大量跨板走线）：
  * 可用区 = (3937 - 2*25边 - 215排针) x (3228.35 - 2*25边) = 3672 x 3178 mil = 11,670,901 mil2
  * "膨胀面积" = Σ(本体宽+20)*(本体高+20)，20mil = 芯片四周走线通道
  * < 85%  -> 单板可行
  * 85~95% -> 勉强
  * > 95%  -> 必须拆
  * 每块新板跨板网络数必须 <= 54（64脚连接器减去 2xVLED+4xGND+4x+5V = 10 脚电源）

加速手段：把每个网络表示成 IC 索引位掩码，跨板判定变成两次按位与。

用法：
  python -I reconcile/plan_split_fast2.py --models .work/models_all --out .work/plans_all
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import os
import random
import sys

PWR_BASE = {"GND", "+5V", "+VLED", "VCC", "VDD", "AGND", "DGND", "+3V3"}
CONN_SIG = 54
USABLE_W = 3937.0 - 2 * 25 - 215
USABLE_H = 3228.35 - 2 * 25
CAP = USABLE_W * USABLE_H
GAP = 20.0
TH_OK, TH_HARD = 0.85, 0.95


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


class Board:
    def __init__(self, path):
        r = json.load(open(path, encoding="utf-8"))
        self.name = r.get("name")
        self.uuid = r.get("uuid")
        ics = [d for d in r["devs"] if d["npin"] >= 14 and d["npin"] != 64]
        self.ics = ics
        self.n = len(ics)
        self.cids = [d["cid"] for d in ics]
        self.idx = {c: i for i, c in enumerate(self.cids)}
        self.area = [(d["body_w"] + GAP) * (d["body_h"] + GAP) for d in ics]
        self.body = [(d["body_w"], d["body_h"]) for d in ics]
        self.tag = [d["tag"] for d in ics]

        # 网络位掩码
        self.netmasks = []          # [(name, mask)]
        self.netpins = []
        for nm, mem in r["nets"].items():
            if is_pwr(nm):
                continue
            m = 0
            cnt = 0
            for c, p in mem:
                if c in self.idx:
                    m |= 1 << self.idx[c]
                    cnt += 1
            if m and bin(m).count("1") >= 2:
                self.netmasks.append((nm, m))
                self.netpins.append(cnt)
        self.full = (1 << self.n) - 1

    def infl(self, mask):
        s = 0.0
        i = 0
        while mask:
            if mask & 1:
                s += self.area[i]
            mask >>= 1
            i += 1
        return s

    def cross(self, mask):
        """mask 与补集的跨网络数。"""
        inv = self.full & ~mask
        c = 0
        for _, m in self.netmasks:
            if (m & mask) and (m & inv):
                c += 1
        return c

    def pack_ok(self, mask):
        """估算该组能否装进一块板（行排布）。"""
        ds = []
        i = 0
        mm = mask
        while mm:
            if mm & 1:
                ds.append(self.body[i])
            mm >>= 1
            i += 1
        if not ds:
            return True, 0.0, 0.0
        A = sum((w + GAP) * (h + GAP) for w, h in ds)
        W, H = USABLE_W, USABLE_H
        cur_w = cur_h = rowh = 0.0
        for w, h in sorted(ds, key=lambda z: -z[0]):
            if cur_w + w + (GAP if cur_w else 0) > W:
                cur_h += rowh + GAP
                cur_w, rowh = w, h
            else:
                cur_w += w + (GAP if cur_w else 0)
                rowh = max(rowh, h)
        cur_h += rowh
        return cur_h <= H, A / CAP, cur_h


def best_split(b: Board, members, tries=40):
    """members: 索引列表。返回 (maskA, score) 或 None。"""
    sub = list(members)
    k = len(sub)
    if k < 2:
        return None
    subfull = 0
    for i in sub:
        subfull |= 1 << i
    tot = b.infl(subfull)

    def ev(maskA):
        maskB = subfull & ~maskA
        if not maskA or not maskB:
            return 1e9, 1e9
        ia, ib = b.infl(maskA), b.infl(maskB)
        pen = 0.0
        if ia > CAP * TH_HARD:
            pen += (ia / CAP - TH_HARD) * 5000
        if ib > CAP * TH_HARD:
            pen += (ib / CAP - TH_HARD) * 5000
        c = 0
        inv = b.full & ~maskA
        for _, m in b.netmasks:
            if (m & maskA) and (m & inv):
                c += 1
        bal = abs(ia - ib) / max(ia + ib, 1.0)
        return c + pen + bal * 6, c

    # 每个 IC 的度数（用于种子）
    deg = collections.Counter()
    for _, m in b.netmasks:
        for i in sub:
            if m >> i & 1:
                deg[i] += 1

    best = None
    rnd = random.Random(hash(tuple(sorted(sub))) & 0xFFFF)
    for t in range(tries):
        pool = sorted(sub, key=lambda i: -deg[i])
        rnd.shuffle(pool)
        target = tot * (0.35 + 0.35 * rnd.random())
        maskA = 0
        cur = 0.0
        for i in pool:
            if cur >= target:
                break
            maskA |= 1 << i
            cur += b.area[i]
        if not maskA or maskA == subfull:
            continue
        s, c = ev(maskA)
        # 单点移动
        for _ in range(400):
            cands = [i for i in sub if maskA >> i & 1]
            if not cands:
                break
            i = rnd.choice(cands)
            if maskA & (1 << i) and not (maskA & ~(1 << i)):
                continue
            m2 = maskA & ~(1 << i)
            s2, _c2 = ev(m2)
            if s2 <= s:
                maskA, s = m2, s2
                continue
            outs = [j for j in sub if not (maskA >> j & 1)]
            if not outs:
                continue
            j = rnd.choice(outs)
            m3 = (maskA & ~(1 << i)) | (1 << j)
            s3, _c3 = ev(m3)
            if s3 <= s:
                maskA, s = m3, s3
        s, c = ev(maskA)
        if best is None or s < best[0]:
            best = (s, maskA, c)
    return best


def plan(b: Board, max_parts=4, force=False, min_parts=2, exact=False):
    full = b.full
    ratio = b.infl(full) / CAP
    if ratio < TH_OK and not force:
        return {"board": b.name, "uuid": b.uuid, "parts": 1,
                "need_split": False, "util": round(ratio, 4),
                "groups": [{"idx": list(range(b.n)), "util": round(ratio, 4),
                            "cross": 0}]}
    groups = [full]
    # exact=True: 每轮只拆最大的那一组，严格凑到 max_parts 块
    # exact=False: 每轮把所有超过阈值的组各拆一次，直到都不超或到 max_parts
    forced = bool(force)
    while len(groups) < max_parts:
        if exact:
            # 只拆当前最大的一组
            gi = max(range(len(groups)), key=lambda i: b.infl(groups[i]))
            g = groups[gi]
            members = [i for i in range(b.n) if g >> i & 1]
            r = best_split(b, members)
            if not r:
                break
            _s, maskA, _c = r
            maskB = g & ~maskA
            if not maskA or not maskB:
                break
            groups = groups[:gi] + [maskA, maskB] + groups[gi + 1:]
            continue

        changed = False
        ng = []
        for g in groups:
            if b.infl(g) / CAP < TH_OK:
                ng.append(g)
                continue
            members = [i for i in range(b.n) if g >> i & 1]
            r = best_split(b, members)
            if not r:
                ng.append(g)
                continue
            _s, maskA, _c = r
            maskB = g & ~maskA
            if not maskA or not maskB:
                ng.append(g)
                continue
            ng.extend([maskA, maskB])
            changed = True
        groups = ng
        if not changed:
            break

    gs = []
    for g in groups:
        idxs = [i for i in range(b.n) if g >> i & 1]
        gs.append({"idx": idxs, "util": round(b.infl(g) / CAP, 4),
                   "cross": b.cross(g),
                   "pack_ok": b.pack_ok(g)[0]})
    return {"board": b.name, "uuid": b.uuid, "parts": len(groups),
            "need_split": True, "util": round(ratio, 4), "groups": gs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-parts", type=int, default=4)
    ap.add_argument("--only")
    ap.add_argument("--force", default="", help="必须拆的板名，逗号分隔")
    ap.add_argument("--force-parts", type=int, default=2,
                    help="force 的板至少拆成几块")
    ap.add_argument("--exact-parts", type=int, default=0,
                    help="force 的板恰好拆成几块（0=不限制）")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    fs = sorted(f for f in os.listdir(a.models)
                if f.endswith(".json") and not f.startswith("_"))
    if a.only:
        fs = [f for f in fs if a.only in f]
    forced = {x.strip() for x in a.force.split(",") if x.strip()}

    out("%-14s %3s %7s %5s  %s"
        % ("board", "IC", "膨胀%", "parts", "分组(利用率/跨网)"))
    summary = []
    for f in fs:
        b = Board(os.path.join(a.models, f))
        if b.name in forced:
            mp = a.exact_parts if a.exact_parts else max(a.max_parts, a.force_parts)
            rec = plan(b, mp, force=True, min_parts=a.force_parts,
                       exact=(a.exact_parts > 0))
        else:
            rec = plan(b, a.max_parts)
        # 把索引翻译成器件标签表，方便人看
        for g in rec["groups"]:
            g["des"] = [b.cids[i] for i in g["idx"]]
            g["tags"] = [b.tag[i] for i in g["idx"]]
        det = " | ".join("g%d:%d片 %.0f%% 跨%d"
                         % (i, len(g["idx"]), g["util"] * 100, g["cross"])
                         for i, g in enumerate(rec["groups"]))
        bad = any(g["cross"] > CONN_SIG or not g.get("pack_ok", True)
                  for g in rec["groups"])
        out("%-14s %3d %6.1f%% %5d  %s%s"
            % (b.name, b.n, rec["util"] * 100, rec["parts"], det,
               "  !!超限" if bad else ""))
        summary.append(rec)
        json.dump(rec, open(os.path.join(a.out, b.name + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        sys.stdout.flush()

    ns = sum(1 for x in summary if x["parts"] == 1)
    tp = sum(x["parts"] for x in summary)
    out("")
    out("原 %d 块 -> 新 %d 块（%d 块不拆，%d 块拆）"
        % (len(summary), tp, ns, len(summary) - ns))
    json.dump(summary, open(os.path.join(a.out, "_plan_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % a.out)


if __name__ == "__main__":
    main()
