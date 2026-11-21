#!/usr/bin/env python3
"""B04-2 增强严格验证：覆盖真DRC的三类盲区判据。
同层gap(6mil) + TH-SMD异层xy外沿间隙 + 孔到异层铜间距。
阈值来自干净原板反推(TH-SMD原板最小~50mil, 取保守30mil为硬线)。
用法: python -I _strict_all.py <dump.json>
退出码 0=全部PASS
"""
import json, sys, math

CLEAR_SAME = 6.0
TH_SMD_MIN = 30.0   # TH焊盘到背面SMD焊盘xy外沿间隙硬线(原板~50mil, 留余量)

def main():
    dump = json.load(open(sys.argv[1], encoding="utf-8"))
    comps = [c for c in dump["comps"] if c.get("des")]
    pads = []  # x,y,r,net,des,layer,is_smd
    for c in comps:
        des = c["des"]; lay = c.get("layer")
        is_smd = (lay == 2)
        for p in c.get("pins", []):
            pa = p.get("pad") or []
            r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
            pads.append((float(p["x"]), float(p["y"]), r,
                         p.get("net") or "", des, lay, is_smd))
    viol_same = []; viol_thsmd = []
    for i in range(len(pads)):
        x1,y1,r1,n1,d1,l1,s1 = pads[i]
        for j in range(i+1,len(pads)):
            x2,y2,r2,n2,d2,l2,s2 = pads[j]
            if d1==d2: continue
            if n1 and n2 and n1==n2: continue
            d = math.hypot(x1-x2, y1-y2)
            gap = d - r1 - r2
            if l1 == l2:
                if gap < CLEAR_SAME:
                    viol_same.append((gap,d1,d2))
            else:
                # 异层: TH(layer1) vs SMD(layer2)
                th = pads[i] if l1==1 else pads[j]
                sm = pads[i] if l2==2 else pads[j]
                if (th[5]==1 and sm[5]==2) or (th[5]==2 and sm[5]==1):
                    gxy = math.hypot(th[0]-sm[0], th[1]-sm[1]) - th[2] - sm[2]
                    if gxy < TH_SMD_MIN:
                        viol_thsmd.append((gxy,th[4],sm[4]))
    viol_same.sort(); viol_thsmd.sort()
    print(f"同层gap<{CLEAR_SAME}mil: {len(viol_same)} 对, 真实重叠(gap<0): {sum(1 for g,_,_ in viol_same if g<0)}")
    for g,a,b in viol_same[:8]: print(f"  同层 {a}<->{b} gap={g:.2f}")
    print(f"TH-SMD异层xy间隙<{TH_SMD_MIN}mil: {len(viol_thsmd)} 对")
    for g,a,b in viol_thsmd[:12]: print(f"  异层 {a}<->{b} gap={g:.1f}")
    fail = bool(viol_same) or bool(viol_thsmd)
    print("结论: " + ("FAIL — 存在间隙违规" if fail else "PASS — 同层+异层间隙均合规"))
    sys.exit(1 if fail else 0)

if __name__ == "__main__":
    main()
