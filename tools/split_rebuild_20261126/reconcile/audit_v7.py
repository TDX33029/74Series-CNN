#!/usr/bin/env python3
"""独立复核 B04 规划产出：不信任规划器的自述，全部从原始数据重算。

校验项：
  1. 器件全覆盖：161 IC + 126 LED + 120 Q + 248 R = 655，无遗漏无重复
  2. LED 组完整性：119 组，每组 4 个器件必须同板
  3. 几何：每件在净空区内、两两不重叠
  4. 接缝：从 B04_model.json 的原始网表重算每刀跨板网数，<= 100
  5. 每板每侧用量：向上 <= 100、向下 <= 100
  6. 电源网不占信号脚
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_plan_v7.json")
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
SEAM_CAP = 100


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def main():
    plan = json.load(open(PLAN, encoding="utf-8"))
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))

    dev = m["devices"]
    nets = m["nets"]
    idx = {(d["board"], d["uid"]): i for i, d in enumerate(dev)}
    UW, UH = plan["uw"], plan["uh"]
    K = plan["n_boards"]

    fail = []
    out("=" * 100)
    out("独立复核  %s" % os.path.basename(PLAN))
    out("=" * 100)
    out("  板数 %d   净空 %.0f x %.0f mil   接缝上限 %d" % (K, UW, UH, SEAM_CAP))

    # ---------- 1. 器件覆盖 ----------
    # 规划里的 unit 是单元编号，需要从 place 里恢复器件
    # place 只含正面件（w>0）；背面件通过 units/refs 拿不到具体器件，
    # 所以这里从 B04_plan_v7.json 的 refs 反查。refs 是单元名（可能是 LED 组名）。
    # 更可靠：重算单元映射，与规划一致。
    units, unit_of = [], {}
    assigned = set()

    def add(kind, members, ref):
        u = len(units)
        for i in members:
            unit_of[i] = u
            assigned.add(i)
        units.append({"kind": kind, "members": list(members), "ref": ref})

    for v in lg.values():
        mem = [idx[tuple(v[k])] for k in ("led", "q", "r_led", "r_base")
               if v.get(k) and tuple(v[k]) in idx]
        if mem:
            add("LEDG", mem, v.get("led_ref"))
    for i, d in enumerate(dev):
        if i not in assigned and d["kind"] != "CONN":
            add(d["kind"], [i], d["ref"])

    u2b = {}
    for bd in plan["boards"]:
        for u in bd["units"]:
            if u in u2b:
                fail.append("单元 %d 重复分配" % u)
            u2b[u] = bd["board"] - 1

    allu = set(range(len(units)))
    missing = allu - set(u2b)
    if missing:
        fail.append("%d 个单元未分配: %s" % (len(missing), sorted(missing)[:10]))

    dev2b = {}
    for u, b in u2b.items():
        for i in units[u]["members"]:
            dev2b[i] = b
    kinds = collections.Counter(dev[i]["kind"] for i in dev2b)
    out("")
    out("  [1] 器件覆盖")
    out("      覆盖 %d 器件  %s" % (len(dev2b), dict(kinds)))
    tot_kinds = collections.Counter(d["kind"] for d in dev)
    for kk in ("IC", "LED", "Q", "R"):
        if kinds.get(kk, 0) != tot_kinds[kk]:
            fail.append("%s 数量不符: 规划 %d / 实际 %d"
                        % (kk, kinds.get(kk, 0), tot_kinds[kk]))
    out("      应为 IC %d LED %d Q %d R %d  ->  %s"
        % (tot_kinds["IC"], tot_kinds["LED"], tot_kinds["Q"], tot_kinds["R"],
           "一致" if not any("数量不符" in f for f in fail) else "不一致"))

    # ---------- 2. LED 组完整性 ----------
    bad_groups = []
    for v in lg.values():
        mem = [idx[tuple(v[k])] for k in ("led", "q", "r_led", "r_base")
               if v.get(k) and tuple(v[k]) in idx]
        bs = {dev2b.get(i) for i in mem}
        if len(bs) != 1 or None in bs:
            bad_groups.append((v.get("led_ref"), bs))
    out("")
    out("  [2] LED 组完整性")
    out("      %d 组，跨板/缺件 %d 组  ->  %s"
        % (len(lg), len(bad_groups), "通过" if not bad_groups else "失败"))
    if bad_groups:
        fail.append("%d 个 LED 组跨板" % len(bad_groups))

    # ---------- 3. 几何 ----------
    out("")
    out("  [3] 几何")
    geom_fail = 0
    total_pl = 0
    for bd in plan["boards"]:
        pl = bd["place"]
        total_pl += len(pl)
        # 校验宽高与 footprint 一致（规划器把尺寸向上取整到 1 mil，容许 <2 mil 差异）
        for p in pl:
            u = p["u"]
            front = [i for i in units[u]["members"] if dev[i]["kind"] in ("IC", "LED")]
            gg = g[dev[front[0]]["fp"]]
            if abs(gg["w0"] + plan["gap"] - p["w"]) > 2.0 or \
               abs(gg["h0"] + plan["gap"] - p["h"]) > 2.0:
                fail.append("板%d 单元%d 尺寸不符 (%.1f vs %d)"
                            % (bd["board"], u, gg["w0"] + plan["gap"], p["w"]))
                geom_fail += 1
            if p["x"] < -1e-6 or p["y"] < -1e-6 or \
               p["x"] + p["w"] > UW + 1e-6 or p["y"] + p["h"] > UH + 1e-6:
                fail.append("板%d 单元%d 越界" % (bd["board"], u))
                geom_fail += 1
        for i in range(len(pl)):
            a = pl[i]
            for j in range(i + 1, len(pl)):
                b = pl[j]
                if a["x"] < b["x"] + b["w"] - 1e-6 and b["x"] < a["x"] + a["w"] - 1e-6 \
                   and a["y"] < b["y"] + b["h"] - 1e-6 and b["y"] < a["y"] + a["h"] - 1e-6:
                    fail.append("板%d 单元%d/%d 重叠" % (bd["board"], a["u"], b["u"]))
                    geom_fail += 1
    out("      正面件总数 %d（应 287）  越界/重叠/尺寸错 %d  ->  %s"
        % (total_pl, geom_fail, "通过" if geom_fail == 0 else "失败"))
    if total_pl != 287:
        fail.append("正面件 %d != 287" % total_pl)

    # ---------- 4. 接缝重算 ----------
    out("")
    out("  [4] 接缝（从原始网表重算）")
    heds = []
    for nm, mem in nets.items():
        if ispwr(nm):
            continue
        s = sorted({dev2b[i] for i, p in mem if i in dev2b})
        if len(s) >= 2:
            heds.append((nm, s))
    out("      跨板信号网 %d（参与接缝统计）" % len(heds))

    seam = [0] * (K - 1)
    for nm, bs in heds:
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            seam[b] += 1
    out("      各刀: %s" % seam)
    out("      最大 %d / %d  ->  %s"
        % (max(seam), SEAM_CAP, "通过" if max(seam) <= SEAM_CAP else "失败"))
    if max(seam) > SEAM_CAP:
        fail.append("接缝超限 %d > %d" % (max(seam), SEAM_CAP))

    # 与规划自述对照
    if seam != plan["seams"]:
        fail.append("接缝与规划自述不符: 重算 %s vs 自述 %s" % (seam, plan["seams"]))
        out("      !! 与规划自述不符: %s" % plan["seams"])
    else:
        out("      与规划自述一致")

    # ---------- 5. 每侧用量 ----------
    up = [0] * K
    dn = [0] * K
    ext = [0] * K
    for nm, bs in heds:
        for b in set(bs):
            ext[b] += 1
        lo, hi = min(bs), max(bs)
        for b in range(lo, hi):
            dn[b] += 1
            up[b + 1] += 1
    out("")
    out("  [5] 每板每侧脚位用量（上限 %d）" % SEAM_CAP)
    out("      %-4s %8s %8s %8s" % ("板", "向上", "向下", "外连网"))
    for b in range(K):
        flag = ""
        if up[b] > SEAM_CAP:
            flag += " 向上超限"
            fail.append("板%d 向上 %d 超限" % (b + 1, up[b]))
        if dn[b] > SEAM_CAP:
            flag += " 向下超限"
            fail.append("板%d 向下 %d 超限" % (b + 1, dn[b]))
        out("      %-4d %8d %8d %8d%s" % (b + 1, up[b], dn[b], ext[b], flag))

    # ---------- 6. 电源 ----------
    out("")
    out("  [6] 电源网")
    pw = [nm for nm in nets if ispwr(nm)]
    out("      电源网 %d 个（不占信号脚，每个连接器固定 10 脚）: %s"
        % (len(pw), sorted(pw)[:8]))

    # ---------- 汇总 ----------
    out("")
    out("=" * 100)
    if fail:
        out("复核失败  %d 项" % len(fail))
        for f in fail[:20]:
            out("  - %s" % f)
        return 1
    out("复核全部通过：器件全覆盖、LED 组不跨板、几何无重叠无越界、接缝 <= %d" % SEAM_CAP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
