#!/usr/bin/env python3
"""主代理严格DRC预测：对dump计算同层不同网络焊盘对的真实间隙gap=d-r1-r2，
按6mil clearance判违规。用于裁决哪些规划方案应用后会DRC Clearance FAIL。
check_all_overlap的tol=2.0会漏判<=2mil真实重叠，故用本脚本严格复核。"""
import json, sys, math, os

CLEAR = 6.0

def main():
    dump = json.load(open(sys.argv[1], encoding="utf-8"))
    comps = [c for c in dump["comps"] if c.get("des")]
    pads = []  # (x,y,r,net,des,layer)
    for c in comps:
        for p in c.get("pins", []):
            pa = p.get("pad") or []
            r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
            pads.append((float(p["x"]), float(p["y"]), r,
                         p.get("net") or "", c["des"], c.get("layer")))
    viol = []  # (gap, d1, d2, net1, net2)
    for i in range(len(pads)):
        x1, y1, r1, n1, des1, l1 = pads[i]
        for j in range(i + 1, len(pads)):
            x2, y2, r2, n2, des2, l2 = pads[j]
            if des1 == des2:
                continue
            if l1 != l2:
                continue
            if n1 and n2 and n1 == n2:
                continue  # 同网络不报clearance
            d = math.hypot(x1 - x2, y1 - y2)
            gap = d - r1 - r2
            if gap < CLEAR:
                viol.append((gap, des1, des2, n1, n2))
    viol.sort()
    # 按器件对聚合(取最小gap)
    pair_min = {}
    for gap, d1, d2, n1, n2 in viol:
        k = tuple(sorted((d1, d2)))
        if k not in pair_min or gap < pair_min[k]:
            pair_min[k] = gap
    npairs = len(pair_min)
    # 真实铜箔重叠 gap<0
    nover = sum(1 for g in pair_min.values() if g < 0)
    overlap_pairs = sorted([(g, k) for k, g in pair_min.items() if g < 0])
    print(f"同层不同网络焊盘对 gap<{CLEAR}mil: {npairs} 对器件, 其中真实重叠(gap<0): {nover} 对")
    for g, k in overlap_pairs[:30]:
        print(f"  真实重叠 {k[0]}<->{k[1]} gap={g:.2f}mil")
    worst = sorted(pair_min.items(), key=lambda kv: kv[1])[:12]
    print("  最小间隙12对:")
    for k, g in worst:
        print(f"    {k[0]}<->{k[1]} gap={g:.2f}mil")
    sys.exit(1 if npairs else 0)

if __name__ == "__main__":
    main()
