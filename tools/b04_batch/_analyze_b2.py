#!/usr/bin/env python3
"""数据驱动诊断B04-2：从干净原板反推TH-SMD/异层安全约束。
1) 原板U的x分布  2) 背面Q/R/RP的xy范围  3) 原板TH焊盘↔背面SMD焊盘最小xy外沿距离(安全线)
4) 失败现场问题芯片的新旧位置与违规对
"""
import json, math, os

DATA="tools/B04_batch/data"
def load(p): return json.load(open(p,encoding="utf-8"))

def pads_of(comps, kinds):
    out=[]
    for c in comps:
        des=c['des']
        if not any(des.startswith(k) for k in kinds): continue
        for p in c.get('pins',[]):
            pa=p.get('pad') or []
            r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
            out.append((float(p['x']),float(p['y']),r,des,p.get('net') or '',c.get('layer')))
    return out

def xy_gap(p1,p2):
    # 焊盘外沿xy间隙(圆近似)
    return math.hypot(p1[0]-p2[0],p1[1]-p2[1])-p1[2]-p2[2]

board=load(f"{DATA}/B04-2_CONV1_board.json")
comps=board['comps']
# U 的 x 分布
ux={}
for c in comps:
    if c['des'].startswith('U'):
        ux.setdefault(round(float(c['x'])),0); ux[round(float(c['x']))]+=1
print("原板U的x分布:", dict(sorted(ux.items())))
# Q/R/RP xy范围(背面)
bk=[c for c in comps if c['des'].startswith(('Q','R')) and not c['des'].startswith('LED')]
if bk:
    print(f"背面Q/R/RP: 数={len(bk)} x∈[{min(float(c['x']) for c in bk):.0f},{max(float(c['x']) for c in bk):.0f}] y∈[{min(float(c['y']) for c in bk):.0f},{max(float(c['y']) for c in bk):.0f}] layers={set(c.get('layer') for c in bk)}")
# LED x
led=[c for c in comps if c['des'].startswith('LED')]
if led: print(f"LED: 数={len(led)} x∈[{min(float(c['x']) for c in led):.0f},{max(float(c['x']) for c in led):.0f}]")

# TH焊盘(U+J) vs 背面SMD焊盘(Q/R/RP) 最小xy外沿间隙(同网络跳过)
th=[p for p in pads_of(comps,('U','J'))]
smd=[p for p in pads_of(comps,('Q','R')) if not p[3].startswith('LED')]
best=[]
for a in th:
    for b in smd:
        if a[4] and b[4] and a[4]==b[4]: continue
        g=xy_gap(a,b)
        best.append((g,a[3],b[3]))
best.sort()
print(f"\n原板 TH-SMD 最小xy外沿间隙 TOP8 (安全线):")
for g,d1,d2 in best[:8]: print(f"  gap={g:.1f}mil {d1}<->{d2}")
print(f"原板该间隙最小值 = {best[0][0]:.1f}mil")

# 失败现场: U7067/U7086/U7087/U7088 新旧位置
afterp="tools/B04_batch/applied/B04-2_CONV1_after.json"
if os.path.exists(afterp):
    after=load(afterp); amap={c['des']:c for c in after['comps']}
    bmap={c['des']:c for c in comps}
    probs=['U7067','U7086','U7087','U7088']
    print("\n失败现场4颗问题芯片 原->新位置:")
    for d in probs:
        if d in amap and d in bmap:
            bc,ac=bmap[d],amap[d]
            print(f"  {d}: ({bc['x']:.0f},{bc['y']:.0f}) -> ({ac['x']:.0f},{ac['y']:.0f})")
