"""Identify which copper layer belongs to which power net by radial copper profile
around through-hole power pins (anti-pad vs direct connection).
Also rasterize G36 region only (no strokes/flashes) to avoid ambiguity.
Run: python -I net_layers.py --gerber-dir ... --probe ... --out ...
"""
import argparse, json, os, math, re
import numpy as np, cv2

AP=argparse.ArgumentParser()
AP.add_argument("--gerber-dir",required=True)
AP.add_argument("--probe",required=True)
AP.add_argument("--out",required=True)
AP.add_argument("--res",type=float,default=0.05)
a=AP.parse_args()
RES=a.res
LAYERS={"Top":"Gerber_TopLayer.GTL","Inner1":"Gerber_InnerLayer1.G1","Inner2":"Gerber_InnerLayer2.G2",
        "Inner3":"Gerber_InnerLayer3.G3","Inner4":"Gerber_InnerLayer4.G4","Bottom":"Gerber_BottomLayer.GBL"}

def region_mask(path):
    lines=open(path,encoding="utf-8",errors="replace").read().splitlines()
    polys=[]; cur=None
    for l in lines:
        l=l.strip()
        if l.startswith("G36"): cur=[]; continue
        if l.startswith("G37"):
            if cur and len(cur)>2: polys.append(cur)
            cur=None; continue
        if cur is not None:
            m=re.match(r"(?:G0[123])?X(-?\d+)Y(-?\d+)D0[12]\*",l)
            if m: cur.append((int(m.group(1))/1e5,int(m.group(2))/1e5))
    H=int(82/RES)+2; W=int(100/RES)+2
    mask=np.zeros((H,W),np.uint8)
    for poly in polys:
        pts=np.array([[int(round(x/RES))+1,int(round((-y)/RES))+1] for x,y in poly],np.int32)
        cv2.fillPoly(mask,[pts],1)
    return mask

MASKS={n:region_mask(os.path.join(a.gerber_dir,f)) for n,f in LAYERS.items()}
print("region-only areas mm2:",{n:round(float(m.sum()*RES*RES),1) for n,m in MASKS.items()})

probe=json.load(open(a.probe,encoding="utf-8",errors="replace"))
fi={n:i for i,n in enumerate(probe["pins"]["fields"])}
rows=probe["pins"]["rows"]
nets=["+5V","+VLED","GND"]
# TH pins only, unique (pin name, x, y) to remove duplicates
seen=set(); th=[]
for r in rows:
    if r[fi["PIN_TYPE"]]!="DIP": continue
    key=(r[fi["PIN_NAME"]],r[fi["PIN_X"]],r[fi["PIN_Y"]])
    if key in seen: continue
    seen.add(key)
    th.append(dict(pin=r[fi["PIN_NAME"]],net=r[fi["NET_NAME"]],
                   x=r[fi["PIN_X"]]*0.0254,y=r[fi["PIN_Y"]]*0.0254,
                   pad=r[fi["PAD_SIZEX"]]*0.0254,hole=r[fi["HOLE_SIZE"]]*0.0254))
print("unique TH pins",len(th))

# radial profile: fraction of copper in annulus [r, r+0.25] mm, r from pad radius to +2mm
def radial(mask,x,y,pad_r):
    px=int(round(x/RES))+1; py=int(round((-y)/RES))+1
    out=[]
    for rr in np.arange(pad_r-0.1, pad_r+2.0, 0.25):
        ro=int(round(rr/RES)); ri=int(round(max(0,rr-0.15)/RES))
        ys,xs=np.mgrid[-ro:ro+1,-ro:ro+1]
        d=np.hypot(xs,ys)
        sel=(d>=ri)&(d<=ro)
        y0,y1=max(0,py-ro),min(mask.shape[0],py+ro+1)
        x0,x1=max(0,px-ro),min(mask.shape[1],px+ro+1)
        sub=mask[y0:y1,x0:x1]
        sm=sel[(y0-(py-ro)):(y1-(py-ro)),(x0-(px-ro)):(x1-(px-ro))]
        val=float(sub[sm].mean()) if sm.any() else 0
        out.append(round(val,2))
    return out

result={}
for net in nets:
    pins=[p for p in th if p["net"]==net]
    # group by component
    prof={n:[] for n in LAYERS}
    for p in pins:
        for n,m in MASKS.items():
            prof[n].append(radial(m,p["x"],p["y"],max(p["pad"],p["hole"])/2))
    result[net]={n:dict(n=len(pins),
                        profile=[round(float(np.mean([q[i] for q in v])),2) for i in range(len(v[0]))],
                        ) for n,v in prof.items()}
    print("\n",net,"TH pins",len(pins))
    for n in LAYERS:
        print("  ",n,"profile",result[net][n]["profile"])
json.dump(result,open(a.out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
