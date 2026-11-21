#!/usr/bin/env python3
"""Diagnose strict_check_all failures in detail."""
import json, sys, math, re
from collections import Counter

dump = json.load(open(sys.argv[1], encoding="utf-8"))
comps = [c for c in dump["comps"] if c.get("des")]
outline = None
for o in dump.get("outline", []):
    poly = o.get("polygon")
    if poly and poly[0] == "R":
        outline = [float(x) for x in poly[1:]]; break
X0, Yt, W, H = outline[:4]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or "")
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

pads = []
for c in comps:
    for p in c.get("pins", []):
        pa = p.get("pad") or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        pads.append((float(p["x"]), float(p["y"]), r, p.get("net") or "", c["des"], c.get("layer")))

# 1 same layer gap
print("=== same-layer gap < 6 mil (top 50 by des pair) ===")
v = Counter()
samples = {}
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1 = pads[i]
    for j in range(i+1, len(pads)):
        x2,y2,r2,n2,d2,l2 = pads[j]
        if d1==d2 or l1!=l2: continue
        if n1 and n2 and n1==n2: continue
        g = math.hypot(x1-x2,y1-y2)-r1-r2
        if g < 6:
            key = (d1,d2)
            v[key]+=1
            if key not in samples: samples[key]=(g,x1,y1,x2,y2,n1,n2)
for (d1,d2),cnt in v.most_common(60):
    g,x1,y1,x2,y2,n1,n2 = samples[(d1,d2)]
    print(f"  {d1:14s}<->{d2:14s} cnt={cnt:3d} min_gap={g:6.2f} ({x1:.0f},{y1:.0f})n={n1[:12]} vs ({x2:.0f},{y2:.0f})n={n2[:12]}")

# 2 body overlap
print("\n=== body overlap > 4 mil^2 ===")
bmap = {}
for c in comps:
    L,W_ = fpLW(c.get("fp"))
    if not L: continue
    rot = abs(c.get("rot",0))%180; w,h=(W_,L) if rot==90 else (L,W_)
    x,y=float(c["x"]),float(c["y"])
    bmap[c["des"]]=(x-w/2,y-h/2,x+w/2,y+h/2,c.get("layer"))
ds=list(bmap)
for i in range(len(ds)):
    for j in range(i+1,len(ds)):
        a,b=bmap[ds[i]],bmap[ds[j]]
        if a[4]!=b[4]: continue
        ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4:
            print(f"  {ds[i]:14s}<->{ds[j]:14s} overlap={ox*oy:.1f} (ox={ox:.1f},oy={oy:.1f})")

# 3 TH-SMD real overlap
print("\n=== TH-SMD real overlap (gap<0) ===")
th=[p for p in pads if p[5]==1 and p[4].startswith("U")]
smd=[p for p in pads if p[5]==2 and p[4].startswith(("Q","R"))]
for a in th:
    for b in smd:
        if a[3] and b[3] and a[3]==b[3]: continue
        g=math.hypot(a[0]-b[0],a[1]-b[1])-a[2]-b[2]
        if g<0:
            print(f"  {a[4]:14s}<->{b[4]:14s} gap={g:.2f} Ucent=({a[0]:.0f},{a[1]:.0f}) Smdcent=({b[0]:.0f},{b[1]:.0f})")
