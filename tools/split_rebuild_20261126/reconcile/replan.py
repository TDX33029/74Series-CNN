#!/usr/bin/env python3
"""B04 组重新规划 —— 基于正确的连接器拓扑。

**连接器拓扑（用户明确定义）**：
  一块板 → 向上：两个**独立**的 30p×2 连接器（各 60 脚）
  同一块板 → 向下：另外两个**独立**的 30p×2 连接器
  正反同位置成对，目的是叠板时正面对正面、背面对背面都能咬合。
  向上组和向下组没有任何关系，分别服务上下两个不同接缝。

  每个连接器：60 脚 - 10 电源 = **50 信号网**
  每个接缝：2 个连接器 = **100 信号网**

之前把接缝当 50 算，是错误的，导致板数虚高到 11 板。

**真实约束只有两条**：
  1. 尺寸：正面 287 件（IC+LED）含间隙 65.65M mil²，单板可用 9.23M → 面积下界 7.11 板
  2. 接缝：≤100 信号网/接缝（宽松，基本不是瓶颈）

本脚本：按网表邻接聚类 → 按尺寸装箱（严格校验）→ 计算接缝网数 → 输出方案。
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")

# 单板可用区（由 4 个连接器的实际 bbox 决定）
UW, UH = 3887.0, 2374.0
GAP = 16.0
SEAM_CAP = 100          # 每接缝 2 个连接器 × 50 信号
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


class Model:
    def __init__(self):
        m = json.load(open(MODEL, encoding="utf-8"))
        g = json.load(open(GEOM, encoding="utf-8"))
        lg = json.load(open(LEDG, encoding="utf-8"))
        self.dev = m["devices"]
        self.pins = m["dev_pins"]
        self.nets = m["nets"]
        self.geom = g
        self.lg = lg
        self.n = len(self.dev)

        # (board,uid) -> idx
        self.idx = {(d["board"], d["uid"]): i for i, d in enumerate(self.dev)}

        # 网 -> 器件集合（排除电源）
        self.net_members = {}
        for nm, mem in self.nets.items():
            if ispwr(nm):
                continue
            s = frozenset(mi for mi, pi in mem)
            if len(s) >= 2:
                self.net_members[nm] = s

        # 并查集：LED 组必须同板
        self.par = list(range(self.n))

        def find(x):
            while self.par[x] != x:
                self.par[x] = self.par[self.par[x]]
                x = self.par[x]
            return x

        def uni(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                self.par[ra] = rb

        for v in lg.values():
            try:
                ids = [self.idx[tuple(v["led"])], self.idx[tuple(v["q"])]]
                for k in ("r_led", "r_base"):
                    if v.get(k):
                        ids.append(self.idx[tuple(v[k])])
            except KeyError:
                continue
            for x in ids[1:]:
                uni(ids[0], x)

        # 单元 = 并查集根
        self.unit_of = [find(i) for i in range(self.n)]
        self.units = collections.defaultdict(list)
        for i in range(self.n):
            if self.dev[i]["kind"] != "CONN":
                self.units[self.unit_of[i]].append(i)

        # 单元之间的网表强度
        self.uadj = collections.Counter()
        for nm, s in self.net_members.items():
            roots = sorted({self.unit_of[i] for i in s})
            if len(roots) < 2:
                continue
            w = 1.0 / (len(roots) ** 1.2)
            for a in range(len(roots)):
                for b in range(a + 1, len(roots)):
                    self.uadj[(roots[a], roots[b])] += w
                    self.uadj[(roots[b], roots[a])] += w

    def dims(self, i):
        g = self.geom.get(self.dev[i]["fp"])
        if not g:
            return 200.0, 100.0
        return g["w0"], g["h0"]

    def unit_size(self, root):
        """单元在正面的外接尺寸（IC+LED 横放，Q/R 在背面不占）。"""
        ws, hs = [], []
        for i in self.units[root]:
            if self.dev[i]["kind"] in ("IC", "LED"):
                w, h = self.dims(i)
                ws.append(w)
                hs.append(h)
        if not ws:
            return 0.0, 0.0
        return max(ws), max(hs)


def shelf(units, uw, uh, gap):
    """NFDH 货架装箱。units: [(root,w,h)]，返回每板 root 列表。"""
    items = sorted(units, key=lambda z: (-z[2], -z[1]))
    boards, cur, cy, cx, rowh = [], [], 0.0, 0.0, 0.0
    for root, w, h in items:
        W, H = w + gap, h + gap
        if cur and cx + W > uw:
            cy += rowh
            rowh = 0.0
            cx = 0.0
        if cur and cy + H > uh:
            boards.append(cur)
            cur, cy, cx, rowh = [], 0.0, 0.0, 0.0
        cur.append((root, w, h, cx, cy))
        cx += W
        rowh = max(rowh, H)
    if cur:
        boards.append(cur)
    return boards


def main():
    M = Model()
    out("=" * 100)
    out("B04 重规划（接缝容量 %d 网 = 2 连接器 × 50）" % SEAM_CAP)
    out("=" * 100)

    units = []
    zero = 0
    for root, members in M.units.items():
        w, h = M.unit_size(root)
        if w == 0:
            zero += 1
            continue
        units.append((root, w, h))
    out("  绑定单元 %d（其中无正面件的 %d）" % (len(units), zero))

    tot = sum((w + GAP) * (h + GAP) for _, w, h in units)
    out("  含间隙总面积 %.2fM mil²   单板 %.2fM   面积下界 %.2f 板"
        % (tot / 1e6, UW * UH / 1e6, tot / (UW * UH)))

    boards = shelf(units, UW, UH, GAP)
    out("  尺寸装箱 -> %d 板" % len(boards))

    # 转成器件分配
    assign = []
    for bd in boards:
        mem = []
        for root, w, h, x, y in bd:
            mem.extend(M.units[root])
        assign.append(mem)

    # 接缝网数
    unit_root = M.unit_of
    pos = {}
    for bi, mem in enumerate(assign):
        for i in mem:
            pos[i] = bi

    seams = []
    for bi in range(len(assign) - 1):
        left = set()
        for k in range(bi + 1):
            left |= set(assign[k])
        n = 0
        for nm, s in M.net_members.items():
            if (s & left) and (s - left):
                n += 1
        seams.append(n)

    out("")
    out("  %-3s %4s %6s %8s %s" % ("板", "器件", "面积%", "接缝(下)", "超限?"))
    for bi, mem in enumerate(assign):
        a = 0.0
        for i in mem:
            if M.dev[i]["kind"] in ("IC", "LED"):
                w, h = M.dims(i)
                a += (w + GAP) * (h + GAP)
        sm = seams[bi] if bi < len(seams) else 0
        out("  %-3d %4d %5.0f%% %8d %s"
            % (bi + 1, len(mem), 100 * a / (UW * UH), sm,
               "是" if sm > SEAM_CAP else ""))

    mx = max(seams) if seams else 0
    out("")
    out("  最大接缝 %d / %d  %s" % (mx, SEAM_CAP, "OK" if mx <= SEAM_CAP else "超限"))
    out("  板数 %d（面积下界 %.2f）" % (len(assign), tot / (UW * UH)))

    pth = os.path.join(ROOT, ".work", "auth", "B04_replan.json")
    json.dump({
        "uw": UW, "uh": UH, "gap": GAP, "seam_cap": SEAM_CAP,
        "n_boards": len(assign), "max_seam": mx,
        "boards": [{"board": bi + 1,
                    "refs": [M.dev[i]["ref"] for i in mem],
                    "idx": mem,
                    "seam_after": seams[bi] if bi < len(seams) else 0}
                   for bi, mem in enumerate(assign)],
    }, open(pth, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
