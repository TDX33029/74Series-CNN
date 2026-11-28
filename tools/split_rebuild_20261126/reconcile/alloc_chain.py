#!/usr/bin/env python3
"""B04 组重组 v6：链式 2×30 SMD 排针/排母方案。

参考器件（用户在新 Board1 的 P1 页给出）：
  H1 = YXY-PZ2.54-2X30PIN-SMT
  footprint HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4
  实测引脚几何：2 排 × 30 脚，pitch 2.54mm，行距 15.24mm，总长 73.66mm

拓扑（用户方案）：
  每张板 **上下各一组 贴片排针 + 贴片排母**（各 60 脚，共 120 脚）
  板与板首尾相扣成链；链尾那块板再保留一个原始 2×32 通孔连接器做模块间互联。

对分配的影响（这是关键）：
  * 单板可用信号脚 ≈ 120 - 电源脚。电源脚要在**每个**连接器上留（因为每条链节
    都要把 GND/+5V/+VLED 传下去），所以单板 120 脚里约有 20 脚是电源，剩 100 信号。
  * 更重要的是：**板内网不必再上连接器**。只有真正跨越板边界的网才占脚。
  * 连接器占板边：上下各约 8mm，IC 可用高度 82-16 = 66mm。

输出：
  .work/auth/B04_chain.json   —— 链序、每板器件、每个接缝的网表、连接器脚位分配
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("a5", os.path.join(ROOT, "reconcile", "alloc_auth5.py"))
a5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a5)

UW, UH = a5.UW, a5.UH
MM = a5.MM
PWR = a5.PWR

# 参考器件实测
CONN_PINS = 60
CONN_LEN_MM = 73.66          # 30 * 2.54
CONN_PITCH_MM = 2.54
CONN_ROWS_GAP_MM = 15.24
# SMD 排针在板面的占高（引脚 + 焊盘 + 阻焊外扩），保守取 8.0mm
CONN_BAND_MM = 8.0
# 板上下各一个
BAND_MM = 2 * CONN_BAND_MM

# 电源脚预算：每个连接器都必须把电源传下去
# GND 4 + +5V 4 + +VLED 2 = 10
PWR_PINS = 10
SIG_PER_CONN = CONN_PINS - PWR_PINS      # 50


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def main():
    p = a5.load()
    groups = collections.defaultdict(list)
    for c in range(p.n):
        groups[p.src[c]].append(c)

    # 可用板高（扣掉上下连接器带）
    uh_new = (82.0 - BAND_MM) * MM
    w_scale = UH / uh_new
    out("")
    out("=" * 100)
    out("一、参考器件与面积代价")
    out("=" * 100)
    out("  器件      YXY-PZ2.54-2X30PIN-SMT (HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4)")
    out("  脚数      %d (2 排 × 30)，pitch %.2fmm，行距 %.2fmm，总长 %.2fmm"
        % (CONN_PINS, CONN_PITCH_MM, CONN_ROWS_GAP_MM, CONN_LEN_MM))
    out("  每板      %d 组（上排针+上排母、下排针+下排母）= 上下各一组"
        "  => 单板对外 %d 脚" % (2, 2 * CONN_PINS))
    out("  板面占高  每个约 %.1fmm，上下各一个 => 扣 %.1fmm" % (CONN_BAND_MM, BAND_MM))
    out("  IC 可用高 %.0fmm -> %.0fmm（mil: %.0f -> %.0f，-%.0f%%）"
        % (82.0, 82.0 - BAND_MM, UH, uh_new, 100 * BAND_MM / 82.0))
    out("  等价宽度放大 %.1f 倍" % w_scale)

    out("")
    out("=" * 100)
    out("二、引脚预算（这是方案的核心收益）")
    out("=" * 100)
    out("  原背板方案：每板 1×64 脚，10 电源 => 54 信号脚")
    out("  链式方案  ：每板 2×60 脚，每连接器 10 电源 => 每连接器 %d 信号脚" % SIG_PER_CONN)
    out("              单板合计可用信号脚 ≈ %d（上下各 %d）" % (2 * SIG_PER_CONN, SIG_PER_CONN))
    out("              且**板内网不再上连接器**，只有跨板网占脚")
    out("  原 6 板需求 %s，其中 3 张顶满 54 —— 这是之前必须拆板的唯一原因"
        % [len({nm for c in groups[b] for nm in p.cell_h[c] if nm in p.bp}) for b in sorted(groups)])

    # 板内网 vs 跨板网
    net_units = {}
    for nm, (cs, hc) in p.hedge.items():
        net_units[nm] = frozenset(p.src[c] for c in cs)
    dist = collections.Counter(len(v) for v in net_units.values())
    out("")
    out("  全部 %d 个信号网按'触及几张原板'分布: %s"
        % (len(net_units), dict(sorted(dist.items()))))
    out("  => %d 个网（%.0f%%）只在一张原板内，链式方案下完全不占连接器脚"
        % (dist[1], 100 * dist[1] / len(net_units)))

    out("")
    out("=" * 100)
    out("三、链序优化（6 张原板全部排列）")
    out("=" * 100)
    units = sorted(groups)
    results = []
    for order in itertools.permutations(units):
        pos = {b: i for i, b in enumerate(order)}
        cuts = [0] * (len(order) - 1)
        through = [0] * len(order)
        for nm, bs in net_units.items():
            if len(bs) < 2:
                continue
            ps = sorted(pos[b] for b in bs)
            for c in range(ps[0], ps[-1]):
                cuts[c] += 1
            for c in range(ps[0] + 1, ps[-1]):
                through[c] += 1
        results.append((max(cuts), sum(cuts), max(through), order, cuts, through))
    results.sort()
    out("  %-30s %7s %7s %9s" % ("链序", "最大割", "总割", "最大穿板"))
    for mx, tot, thr, order, cuts, through in results[:8]:
        out("  %-30s %7d %7d %9d   %s"
            % ("-".join(o.replace("B04-", "").replace("_CONV1", "") for o in order),
               mx, tot, thr, cuts))
    best = results[0]
    mx, tot, thr, order, cuts, through = best
    out("")
    out("  **最优链序**: %s" % " -> ".join(o.replace("B04-", "").replace("_CONV1", "") for o in order))
    out("  最大接缝割网 %d / %d 可用信号脚  -> 余量 %d 脚（%.0f%% 占用）"
        % (mx, SIG_PER_CONN, SIG_PER_CONN - mx, 100 * mx / SIG_PER_CONN))
    out("  最大穿板流量 %d 网" % thr)

    out("")
    out("=" * 100)
    out("四、每张原板在链式方案下的面积占用")
    out("=" * 100)
    out("  %-13s %6s %8s %10s %8s" % ("原板", "IC数", "原宽%", "扣边后宽%", "结论"))
    need_split = []
    for b in sorted(groups):
        w = a5.width(p, groups[b])
        w2 = w * w_scale
        ok = w2 <= UW
        if not ok:
            need_split.append(b)
        out("  %-13s %6d %7.0f%% %9.0f%% %8s"
            % (b, len(groups[b]), 100 * w / UW, 100 * w2 / UW,
               "放得下" if ok else "须拆"))
    out("")
    out("  须拆的原板: %s" % (", ".join(need_split) if need_split else "无"))

    out("")
    out("=" * 100)
    out("五、板数结论")
    out("=" * 100)
    # 逐板算：宽度 / (UW * 目标)，目标 = 1.0（刚好放下）与 0.85（留裕量）
    for tgt in (1.0, 0.90, 0.80):
        tot_b = 0
        plan = {}
        for b in sorted(groups):
            w2 = a5.width(p, groups[b]) * w_scale
            n = max(1, math.ceil(w2 / (UW * tgt) - 1e-9))
            plan[b] = n
            tot_b += n
        out("  目标占用 %3.0f%%: %s  => 合计 %d 张板"
            % (100 * tgt,
               " ".join("%s×%d" % (b.replace("B04-", "").replace("_CONV1", ""), n)
                        for b, n in plan.items()),
               tot_b))
    out("")
    out("  对照：原背板方案（54 信号脚/板）")
    out("        6 板时 3 张顶满 -> 必须拆 -> 曾算出 9/12/15 板")
    out("        链式方案解掉了引脚瓶颈，只剩面积约束")

    out("")
    out("=" * 100)
    out("六、链式方案必须解决的工程问题")
    out("=" * 100)
    issues = [
        ("电源过链", "GND/+5V/+VLED 在每条链节都要占脚并把电流传给后面所有板。"
                    "末端链节的 +5V 要承担全链电流，若单脚限流 3A，须按实际电流分配多脚。"),
        ("穿板流量", "最大 %d 个网在中间板上只是过境，要占走线通道但不服务本板。"
                    "6 层板的 Inner1/Inner3 可做 GND/+5V，穿板信号走 Inner2/Inner4。" % thr),
        ("单点故障", "链式是串行拓扑，任一链节接触不良则其后全部失联。"
                    "背板是星形。此点用户已明确表示可接受。"),
        ("装配顺序", "必须按链序插装；维修中间板需拆除其后所有板。用户已接受。"),
        ("机械强度", "SMD 排针插拔力全压焊盘。用户已明确表示不需要考虑。"),
        ("链尾连接器", "末端保留原始 2×32 通孔连接器做模块间互联，与原系统向后兼容。"),
    ]
    for k, v in issues:
        out("  * %-10s %s" % (k, v))

    # 落盘：链序 + 每接缝网表
    rec = {"connector": {
        "device": "YXY-PZ2.54-2X30PIN-SMT",
        "footprint": "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4",
        "pins": CONN_PINS, "pitch_mm": CONN_PITCH_MM,
        "length_mm": CONN_LEN_MM, "band_mm": CONN_BAND_MM,
    }, "pwr_pins_per_conn": PWR_PINS, "sig_per_conn": SIG_PER_CONN,
        "band_total_mm": BAND_MM, "usable_h_mil": uh_new,
        "chain": [], "seams": []}

    pos = {b: i for i, b in enumerate(order)}
    for i, b in enumerate(order):
        w = a5.width(p, groups[b])
        rec["chain"].append({
            "pos": i + 1, "src": b, "n_ic": len(groups[b]),
            "width_mil": round(w, 1),
            "width_pct_raw": round(100 * w / UW, 1),
            "width_pct_with_band": round(100 * w * w_scale / UW, 1),
        })
    for i in range(len(order) - 1):
        a, bb = order[i], order[i + 1]
        shared = {nm for nm, bs in net_units.items() if a in bs and bb in bs}
        thru = {nm for nm, bs in net_units.items()
                if (a in bs or bb in bs) is False and False}
        # 真正要通过接缝 i 的网：触及位置 <= i 且 >= i+1 的网
        crossing = set()
        for nm, bs in net_units.items():
            ps = [pos[x] for x in bs]
            if min(ps) <= i < max(ps):
                crossing.add(nm)
        rec["seams"].append({
            "seam": i + 1, "left": a, "right": bb,
            "n_crossing": len(crossing),
            "crossing_nets": sorted(crossing),
            "cap_sig": SIG_PER_CONN,
            "ok": len(crossing) <= SIG_PER_CONN,
        })

    pth = os.path.join(ROOT, ".work", "auth", "B04_chain.json")
    os.makedirs(os.path.dirname(pth), exist_ok=True)
    json.dump(rec, open(pth, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % pth)
    return 0


if __name__ == "__main__":
    sys.exit(main())
