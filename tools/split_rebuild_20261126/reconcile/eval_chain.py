#!/usr/bin/env python3
"""评估"链式贴片排针"方案 vs 原"背板 64 脚"方案的引脚代价。

链式拓扑（用户提案）：
  每板上下各一个 30p×2 = 60 脚贴片排针/排母，板与板首尾相扣成一条链；
  链尾那张板保留原始 32p×2 = 64 脚做模块间互联。

对照（原设计）：
  每板一个 64 脚连接器，全部插在同一块背板上。

关键量化：
  1. 每条链路的"割网数" = 跨过该接缝的信号网数，必须 <= 可用信号脚
  2. 穿板流量 = 跨越该板的网（既不从本板起、也不在本板止），
     这些网要在本板从上方连接器直通到下方连接器，占走线通道但不占本板 IC 的脚
  3. 每板两个连接器 => 单板信号脚上限 ≈ 2×可用信号脚
  4. 面积代价：连接器占据板边条带，IC 可用高度减少
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("a5", os.path.join(ROOT, "reconcile", "alloc_auth5.py"))
a5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a5)

PWR = a5.PWR
UW, UH = a5.UW, a5.UH
MM = a5.MM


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

    # 每张原板的"边界网"集合（= 必须过接缝的网）
    unit_nets = {}
    for b, mem in groups.items():
        s = set()
        for c in mem:
            for nm in p.cell_h[c]:
                s.add(nm)
        unit_nets[b] = s

    # 全组所有网及其触及的原板集合
    net_units = {}
    for nm, (cs, hc) in p.hedge.items():
        bs = {p.src[c] for c in cs}
        net_units[nm] = frozenset(bs)

    print("=" * 100)
    print("一、引脚预算")
    print("=" * 100)
    for pins in (60, 64):
        for pw in (10, 14, 16):
            print("  %d 脚连接器 - %2d 电源脚 = %2d 信号脚" % (pins, pw, pins - pw))
    print()
    print("  原设计：64 脚 - 10 电源 = 54 信号脚/板（已实测：原板用满 53/54/51/38/48/48）")
    print("  链式  ：60 脚 - 10 电源 = 50 信号脚/链路；单板有两个连接器 => 上限约 100")

    print()
    print("=" * 100)
    print("二、把 6 张原板串成一条链：所有排列的割网数（共 %d 种）" % len(list(itertools.permutations(units_of(unit_nets)))))
    print("=" * 100)
    units = units_of(unit_nets)
    results = []
    for order in itertools.permutations(units):
        pos = {b: i for i, b in enumerate(order)}
        spans = []
        for nm, bs in net_units.items():
            if len(bs) < 2:
                continue
            ps = [pos[b] for b in bs]
            spans.append((nm, min(ps), max(ps)))
        k = len(order)
        cuts = [0] * (k - 1)
        through = [0] * k
        for nm, lo, hi in spans:
            for c in range(lo, hi):
                cuts[c] += 1
            # 穿板：lo < pos < hi 的中间板
            for c in range(lo + 1, hi):
                through[c] += 1
        results.append((max(cuts), sum(cuts), order, cuts, through))
    results.sort()
    print("  %-32s %6s %8s %-34s %s" % ("链序（从左到右）", "最大割", "总割", "各接缝割网", "各板穿板流量"))
    for mx, tot, order, cuts, through in results[:6]:
        print("  %-32s %6d %8d %-34s %s"
              % ("-".join(o.replace("B04-", "").replace("_CONV1", "") for o in order),
                 mx, tot, str(cuts), str(through)))
    print("  ...")
    for mx, tot, order, cuts, through in results[-3:]:
        print("  %-32s %6d %8d %-34s %s"
              % ("-".join(o.replace("B04-", "").replace("_CONV1", "") for o in order),
                 mx, tot, str(cuts), str(through)))
    best = results[0]
    print()
    print("  最优链序最大割网 %d / 50 可用信号脚  -> 余量 %d 脚（%.0f%% 占用）"
          % (best[0], 50 - best[0], 100 * best[0] / 50))

    print()
    print("=" * 100)
    print("三、对照：原背板方案（每板 64 脚，信号脚 54）")
    print("=" * 100)
    bp_need = []
    for b in sorted(groups):
        s = {nm for c in groups[b] for nm in p.cell_h[c] if nm in p.bp}
        bp_need.append(len(s))
    print("  各板信号脚需求: %s   总计 %d" % (bp_need, sum(bp_need)))
    print("  单板上限 54 -> 3 张板已顶满（54/54/51），零余量")
    print("  这就是为什么之前必须拆板：不是面积不够，是脚不够")

    print()
    print("=" * 100)
    print("四、链式方案下能否回到 6 板？")
    print("=" * 100)
    mx, tot, order, cuts, through = best
    print("  最优链序：%s" % " -> ".join(o.replace("B04-", "").replace("_CONV1", "") for o in order))
    print("  %-4s %-13s %6s %7s %8s %9s" % ("位置", "原板", "IC数", "板宽%", "上接缝", "下接缝"))
    for i, b in enumerate(order):
        w = a5.width(p, groups[b])
        up = cuts[i - 1] if i > 0 else 0
        dn = cuts[i] if i < len(cuts) else 0
        print("  %-4d %-13s %6d %6.0f%% %8d %9d"
              % (i + 1, b, len(groups[b]), 100 * w / UW, up, dn))
    print()
    print("  单板最大连接器负载 = max(上,下) = %d / 50 信号脚" % mx)
    print("  穿板流量最大 = %d 网（这些网在本板只是过境，需布一根直通线）" % max(through))

    print()
    print("=" * 100)
    print("五、面积代价：连接器占板边")
    print("=" * 100)
    pitch = 2.54
    conn_len = 30 * pitch            # 76.2 mm
    conn_h = 6.0                     # 含焊盘与禁布区的板面占高（mm）
    print("  30p×2 @ %.2fmm 间距：本体长 %.1fmm（100mm 边可放），占板高约 %.1fmm/个" % (pitch, conn_len, conn_h))
    print("  上下各一个 => IC 可用高度 82 - 2×%.0f = %.0f mm（损失 %.0f%%）" % (conn_h, 82 - 2 * conn_h, 100 * 2 * conn_h / 82))
    uh_new = (82 - 2 * conn_h) * MM
    print("  可用高度 %.0f mil -> %.0f mil，列装箱所需宽度放大约 %.0f%%"
          % (UH, uh_new, 100 * (UH / uh_new - 1)))
    print()
    print("  各原板在高度缩减后的宽度需求：")
    print("  %-13s %8s %10s %10s" % ("原板", "原宽%", "缩高后宽%", "结论"))
    for b in sorted(groups):
        w = a5.width(p, groups[b])
        # 粗算：宽度与可用高度成反比（列装箱近似）
        w2 = w * UH / uh_new
        print("  %-13s %7.0f%% %9.0f%% %10s"
              % (b, 100 * w / UW, 100 * w2 / UW, "放得下" if w2 <= UW else "超宽，须拆"))

    print()
    print("=" * 100)
    print("六、结论")
    print("=" * 100)
    print("  1. 引脚：链式最优序最大割 %d，远低于 50 信号脚上限；单板两连接器 => 脚不再是瓶颈" % mx)
    print("  2. 但板数仍受面积约束：B04-1 原宽 97%，扣掉连接器占边后约 %d%%，必须拆"
          % round(100 * a5.width(p, groups["B04-1_CONV1"]) * UH / uh_new / UW))
    print("  3. 链式方案真正省掉的是为了引脚而拆的那部分板，不是为了面积而拆的部分")
    print("  4. 风险见下：穿板流量、电源过链、单点故障、装配顺序、散热")

    return 0


def units_of(unit_nets):
    return sorted(unit_nets)


if __name__ == "__main__":
    sys.exit(main())
