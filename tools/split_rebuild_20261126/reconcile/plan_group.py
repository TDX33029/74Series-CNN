#!/usr/bin/env python3
"""组级拆分：把一组原板的所有 IC 合并成一个池，再按连接关系重新切成 N 块。

与 plan_split_fast2 的区别：
  plan_split_fast2 是"单板级"—— 一块原板拆成几块，板与板的划分不变。
  本脚本是"组级"—— 无视原板边界，把整组的 IC 合并后重新切 N 块。

用途：B05 组原来 2 张板（B05-1 + B05-2），现在要拆成 3 张。

判据（与单板级一致）：
  膨胀面积 = Σ(本体宽+20)*(本体高+20) <= 85% * 11,670,901
  跨板网络 <= 54（64脚连接器 - 10脚电源）

用法：
  python -I reconcile/plan_group.py --models .work/models_all \
         --group B05 --parts 3 --out .work/plans_group/B05
"""
from __future__ import annotations

import argparse
import collections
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
TH_OK = 0.85


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def is_pwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR_BASE


class Group:
    def __init__(self, model_dir, prefix):
        self.files = sorted(f for f in os.listdir(model_dir)
                            if f.startswith(prefix) and f.endswith(".json"))
        self.cids = []
        self.body = []
        self.tag = []
        self.area = []
        self.src = []              # cid -> 原板名
        idx = {}
        self.nets = []             # [(name, mask)]
        self.boards = []
        for f in self.files:
            r = json.load(open(os.path.join(model_dir, f), encoding="utf-8"))
            bname = r.get("name") or f[:-5]
            self.boards.append(bname)
            ics = [d for d in r["devs"] if d["npin"] >= 14 and d["npin"] != 64]
            local = {}
            for d in ics:
                local[d["cid"]] = len(self.cids)
                idx[d["cid"]] = len(self.cids)
                self.cids.append(d["cid"])
                self.body.append((d["body_w"], d["body_h"]))
                self.tag.append(d["tag"])
                self.area.append((d["body_w"] + GAP) * (d["body_h"] + GAP))
                self.src.append(bname)
            for nm, mem in r["nets"].items():
                if is_pwr(nm):
                    continue
                m = 0
                for c, p in mem:
                    if c in local:
                        m |= 1 << idx[c]
                if m and bin(m).count("1") >= 2:
                    self.nets.append((nm, m))
        self.n = len(self.cids)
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
        inv = self.full & ~mask
        c = 0
        for _, m in self.nets:
            if (m & mask) and (m & inv):
                c += 1
        return c

    def pack_h(self, mask):
        ds = []
        i = 0
        mm = mask
        while mm:
            if mm & 1:
                ds.append(self.body[i])
            mm >>= 1
            i += 1
        cur_w = cur_h = rowh = 0.0
        for w, h in sorted(ds, key=lambda z: -z[0]):
            if cur_w + w + (GAP if cur_w else 0) > USABLE_W:
                cur_h += rowh + GAP
                cur_w, rowh = w, h
            else:
                cur_w += w + (GAP if cur_w else 0)
                rowh = max(rowh, h)
        return cur_h + rowh


def kpartition(g: Group, k: int, seeds: int = 300):
    """把全集切成 k 块：优先少跨板网络，其次面积均衡、单块装得下。"""
    tot = g.infl(g.full)

    def ev(masks):
        c = 0
        for _, m in g.nets:
            owners = 0
            for mk in masks:
                if m & mk:
                    owners += 1
                    if owners > 1:
                        break
            if owners > 1:
                c += 1
        pen = 0.0
        ars = []
        for mk in masks:
            if not mk:
                return (1e9, 1e9, [])
            a = g.infl(mk)
            ars.append(a)
            if a > CAP * 0.62:
                pen += (a / CAP - 0.62) * 20000
            if g.pack_h(mk) > USABLE_H:
                pen += (g.pack_h(mk) / USABLE_H - 1.0) * 300
        mn, mx = min(ars), max(ars)
        bal = (mx - mn) / max(mx, 1.0)
        return (c + pen + bal * 120, c, ars)

    best = None
    rnd = random.Random(20261128)
    # 度数
    deg = collections.Counter()
    for _, m in g.nets:
        for i in range(g.n):
            if m >> i & 1:
                deg[i] += 1
    order = sorted(range(g.n), key=lambda i: -deg[i])

    for t in range(seeds):
        pool = list(order)
        rnd.shuffle(pool)
        masks = [0] * k
        loads = [0.0] * k
        for i in pool:
            # 选：装得下 + 与已有成员连接最强 + 当前最空
            bestc, bests = None, None
            for ci in range(k):
                if loads[ci] + g.area[i] > CAP * 0.62:
                    continue
                s = sum(1 for _, m in g.nets
                        if (m >> i & 1) and (m & masks[ci]))
                sc = (-s, loads[ci])
                if bests is None or sc < bests:
                    bests, bestc = sc, ci
            if bestc is None:
                bestc = min(range(k), key=lambda ci: loads[ci])
            masks[bestc] |= 1 << i
            loads[bestc] += g.area[i]

        cur = list(masks)
        cs = ev(cur)[0]
        for _ in range(3000):
            a, b = rnd.sample(range(k), 2)
            cands = [i for i in range(g.n) if cur[a] >> i & 1]
            if not cands:
                continue
            i = rnd.choice(cands)
            outs = [j for j in range(g.n) if not (cur[b] >> j & 1)]
            if not outs:
                continue
            j = rnd.choice(outs)
            t2 = list(cur)
            t2[a] = (cur[a] & ~(1 << i))
            t2[b] = (cur[b] | (1 << i))
            if not t2[a]:
                continue
            s2 = ev(t2)[0]
            if s2 <= cs:
                cur, cs = t2, s2
            else:
                t3 = list(cur)
                t3[a] = (cur[a] & ~(1 << i)) | (1 << j)
                t3[b] = (cur[b] & ~(1 << j)) | (1 << i)
                s3 = ev(t3)[0]
                if s3 <= cs:
                    cur, cs = t3, s3
        s = ev(cur)
        if best is None or s[0] < best[0][0]:
            best = (s, list(cur))
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--group", required=True)
    ap.add_argument("--parts", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", type=int, default=200)
    a = ap.parse_args()

    g = Group(a.models, a.group)
    out("组 %s: %d 张原板 (%s)" % (a.group, len(g.boards), ",".join(g.boards)))
    out("  合计 %d 片 IC, 膨胀面积 %.1f%%"
        % (g.n, 100 * g.infl(g.full) / CAP))
    out("  切 %d 块" % a.parts)

    r = kpartition(g, a.parts, a.seeds)
    if not r:
        out("!! 无解")
        return 2
    s, masks = r
    c, cross, ars = s
    out("\n结果: 跨板网 %d, 各块利用率 %s"
        % (c, " ".join("%.0f%%" % (100 * x / CAP) for x in ars)))

    groups = []
    for i, mk in enumerate(masks):
        idxs = [j for j in range(g.n) if mk >> j & 1]
        groups.append({
            "idx": idxs,
            "des": [g.cids[j] for j in idxs],
            "tags": [g.tag[j] for j in idxs],
            "src": [g.src[j] for j in idxs],
            "util": round(g.infl(mk) / CAP, 4),
            "cross": g.cross(mk),
            "pack_h": round(g.pack_h(mk), 1),
        })
        srccnt = collections.Counter(g.src[j] for j in idxs)
        out("  板%d: %2d 片  利用率 %5.1f%%  跨网 %2d  来源 %s"
            % (i + 1, len(idxs), 100 * g.infl(mk) / CAP, g.cross(mk),
               ",".join("%s x%d" % (k, v) for k, v in srccnt.items())))

    rec = {"group": a.group, "parts": a.parts, "orig_boards": g.boards,
           "groups": groups, "cross_total": c}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(rec, open(a.out + ".json", "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s.json" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
