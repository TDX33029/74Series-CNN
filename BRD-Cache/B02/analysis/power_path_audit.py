"""Power plane net inference, widest-path (max-min-width) analysis from connector to
loads, bottleneck bridge width measurement, track width inventory, and island check.
Run: python -I power_path_audit.py --gerber-dir ... --probe ... --out ...
"""
import argparse, json, os, math, re, collections, heapq
import numpy as np, cv2
from scipy import ndimage

AP = argparse.ArgumentParser()
AP.add_argument("--masks", required=True)
AP.add_argument("--probe", required=True)
AP.add_argument("--gerber-dir", required=True)
AP.add_argument("--out", required=True)
AP.add_argument("--res", type=float, default=0.05)
a = AP.parse_args()

RES = a.res
masks = np.load(a.masks)
names = ["Top","Inner1","Inner2","Inner3","Inner4","Bottom"]
X0, Y0 = 0.0, -81.999
H, W = masks.shape[1:]
probe = json.load(open(a.probe, encoding="utf-8", errors="replace"))
fi = {n:i for i,n in enumerate(probe["pins"]["fields"])}
rows = probe["pins"]["rows"]

def px(x,y):
    return int(round((x-X0)/RES)), int(round((y-Y0)/RES))

# ---------- 1. net-layer inference: annulus coverage just outside pad ----------
# Region mask excludes pads => distinguish thermal spokes (plane net) from anti-pad.
def region_only(path):
    lines=open(path,encoding="utf-8",errors="replace").read().splitlines()
    polys=[];cur=None
    for l in lines:
        l=l.strip()
        if l.startswith("G36"): cur=[]; continue
        if l.startswith("G37"):
            if cur and len(cur)>2: polys.append(cur)
            cur=None;continue
        if cur is not None:
            m=re.match(r"(?:G0[123])?X(-?\d+)Y(-?\d+)D0[12]\*",l)
            if m: cur.append((int(m.group(1))/1e5,int(m.group(2))/1e5))
    mask=np.zeros((H,W),np.uint8)
    for poly in polys:
        pts=np.array([px(x,y) for x,y in poly],np.int32)
        cv2.fillPoly(mask,[pts],1)
    return mask

REGM = {}
for i,n in enumerate(names):
    fn={"Top":"Gerber_TopLayer.GTL","Inner1":"Gerber_InnerLayer1.G1","Inner2":"Gerber_InnerLayer2.G2",
        "Inner3":"Gerber_InnerLayer3.G3","Inner4":"Gerber_InnerLayer4.G4","Bottom":"Gerber_BottomLayer.GBL"}[n]
    REGM[n]=region_only(os.path.join(a.gerber_dir,fn))

def annulus(mask,x,y,r0,r1):
    cx,cy=px(x,y)
    ro=int(math.ceil(r1/RES)); ri=int(math.floor(r0/RES))
    yy,xx=np.mgrid[-ro:ro+1,-ro:ro+1]
    d=np.hypot(xx,yy)*RES
    sel=(d>=r0)&(d<=r1)
    sub=mask[max(0,cy-ro):min(H,cy+ro+1),max(0,cx-ro):min(W,cx+ro+1)]
    ss=sel[max(0,ro-cy):max(0,ro-cy)+sub.shape[0],max(0,ro-cx):max(0,ro-cx)+sub.shape[1]]
    return float(sub[ss].mean()) if ss.any() else 0.0

seen=set(); th=[]
for r in rows:
    if r[fi["PIN_TYPE"]]!="DIP": continue
    key=(r[fi["PIN_NAME"]],r[fi["PIN_X"]],r[fi["PIN_Y"]])
    if key in seen: continue
    seen.add(key)
    th.append(dict(pin=r[fi["PIN_NAME"]],net=r[fi["NET_NAME"]],
                   x=r[fi["PIN_X"]]*0.0254,y=r[fi["PIN_Y"]]*0.0254,
                   pad=r[fi["PAD_SIZEX"]]*0.0254,hole=r[fi["HOLE_SIZE"]]*0.0254))

net_layer={}
for net in ["+5V","+VLED","GND"]:
    pins=[p for p in th if p["net"]==net]
    net_layer[net]={}
    for n in names:
        vals=[annulus(REGM[n],p["x"],p["y"],0.9,1.15) for p in pins]
        net_layer[net][n]=dict(n=len(pins),mean=round(float(np.mean(vals)),3),
                               median=round(float(np.median(vals)),3),
                               frac_gt015=round(float(np.mean([v>0.15 for v in vals])),3))
print("NET-LAYER inference (annulus 0.9-1.15mm, region-only)")
for net,v in net_layer.items():
    print(" ",net,{n:(v[n]["mean"],v[n]["frac_gt015"]) for n in names})

# inferred mapping from strongest annulus signal, enforce 2 layers/net
scores={net:sorted(names,key=lambda n:-net_layer[net][n]["mean"])[:2] for net in net_layer}
print("  inferred:",scores)

# ---------- 2. EDT and widest path ----------
EDT={}
for n in names:
    m=masks[names.index(n)].astype(np.uint8)
    nl,lab,st,_=cv2.connectedComponentsWithStats(m,8)
    main=1+int(np.argmax(st[1:,4]))
    EDT[n]=cv2.distanceTransform((lab==main).astype(np.uint8),cv2.DIST_L2,5)*RES

def widest_path_width(maskname, src, dst, thresholds=(0.25,0.3,0.4,0.5,0.6,0.8,1.0,1.5,2.0,3.0)):
    """Return max threshold t such that src and dst are connected in EDT>=t."""
    dd=EDT[maskname]
    x0,y0=px(*src); x1,y1=px(*dst)
    if not(0<=x0<W and 0<=y0<H and 0<=x1<W and 0<=y1<H): return None
    for t in reversed(thresholds):
        m=(dd>=t).astype(np.uint8)
        nl,lab,st,_=cv2.connectedComponentsWithStats(m,8)
        if lab[y0,x0] and lab[y0,x0]==lab[y1,x1]:
            return t
    return 0.0

# connector pins by net
conn={}
for p in th:
    if p["pin"].startswith("J20101"):
        conn.setdefault(p["net"],[]).append(p)
load={net:[p for p in th if p["net"]==net and not p["pin"].startswith("J20101")] for net in ["+5V","+VLED","GND"]}
paths={}
for net,layers in scores.items():
    src=conn.get(net,[])
    if not src: continue
    s=(src[0]["x"],src[0]["y"])
    out=[]
    for p in load[net][:40]:
        d=(p["x"],p["y"])
        ws={n:widest_path_width(n,s,d) for n in layers}
        out.append(dict(pin=p["pin"],x=round(p["x"],2),y=round(p["y"],2),widths=ws))
    paths[net]=dict(source=src[0]["pin"],source_xy=[round(v,3) for v in s],loads=out)

# ---------- 3. bottleneck bridges: min bbox dim of removed components ----------
bridges={}
for n in names:
    m=masks[names.index(n)].astype(np.uint8)
    nl,lab,st,_=cv2.connectedComponentsWithStats(m,8)
    main=1+int(np.argmax(st[1:,4]))
    plane=(lab==main).astype(np.uint8)
    for R in (0.75,1.0):
        rp=int(round(R/RES))
        ker=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*rp+1,2*rp+1))
        op=cv2.morphologyEx(plane,cv2.MORPH_OPEN,ker)
        removed=(plane&(1-op)).astype(np.uint8)
        n2,l2,s2,c2=cv2.connectedComponentsWithStats(removed,8)
        comps=[]
        for c in range(1,n2):
            x,y,w,h,ar=s2[c]
            if ar*RES*RES<0.3: continue
            px_,py_=c2[c]
            # only count if it spans a channel: bbox aspect > 1.5
            ww,hh=w*RES,h*RES
            short=min(ww,hh); long=max(ww,hh)
            if long/short<1.3: continue
            test=plane.copy(); test[l2==c]=0
            nt,lt,stt,_=cv2.connectedComponentsWithStats(test,8)
            areas=sorted([q[4]*RES*RES for q in stt[1:]],reverse=True)
            split=sum(1 for q in areas if q>0.25*float(st[main,4])*RES*RES)
            comps.append(dict(x=round(X0+px_*RES,3),y=round(Y0+py_*RES,3),
                              short_mm=round(short,2),long_mm=round(long,2),
                              area_mm2=round(ar*RES*RES,2),split=split))
        comps.sort(key=lambda z:(-z["split"],z["short_mm"]))
        bridges.setdefault(n,{})[f"R{R}"]=dict(n=len(comps),top=comps[:20])

# ---------- 4. Track width inventory ----------
tracks={}
for n,fn in {"Top":"Gerber_TopLayer.GTL","Inner1":"Gerber_InnerLayer1.G1","Inner2":"Gerber_InnerLayer2.G2",
             "Inner3":"Gerber_InnerLayer3.G3","Inner4":"Gerber_InnerLayer4.G4","Bottom":"Gerber_BottomLayer.GBL"}.items():
    lines=open(os.path.join(a.gerber_dir,fn),encoding="utf-8",errors="replace").read().splitlines()
    aps={}
    for l in lines:
        m=re.match(r"%ADD(\d+)([A-Z])([^%]*)%",l.strip())
        if m: aps[m.group(1)]=(m.group(2),float(re.findall(r"[-+]?\d*\.?\d+",m.group(3))[0]))
    sec="header"; ap=None; cnt=collections.Counter(); pts=collections.defaultdict(list)
    for l in lines:
        l=l.strip()
        if l.startswith("G04"):
            low=l.lower()
            if "track start" in low: sec="track"
            elif "start" in low: sec="other"
            elif "end" in low: sec="header"
            continue
        m=re.match(r"G54D(\d+)\*",l)
        if m: ap=m.group(1);continue
        if "D01*" in l or "D03*" in l:
            if sec=="track":
                cnt[ap]+=1
                m2=re.search(r"X(-?\d+)Y(-?\d+)",l)
                if m2: pts[ap].append((int(m2.group(1))/1e5,int(m2.group(2))/1e5))
    tracks[n]={("D"+k):dict(ap=aps.get(k),count=v,
                            first_pts=[[round(q,3) for q in p] for p in pts[k][:5]]) for k,v in cnt.items()}

# ---------- 5. islands: small CC with power pin inside ----------
islands={}
for n in names:
    m=masks[names.index(n)].astype(np.uint8)
    nl,lab,st,cen=cv2.connectedComponentsWithStats(m,8)
    big=1+int(np.argmax(st[1:,4]))
    items=[]
    for c in range(1,nl):
        if c==big: continue
        ar=float(st[c,4])*RES*RES
        if ar<1: continue
        cx,cy=cen[c]
        x=X0+cx*RES; y=Y0+cy*RES
        # power pins within this island
        pins=[]
        for p in th:
            if p["net"] not in ("+5V","+VLED","GND"): continue
            xx,yy=px(p["x"],p["y"])
            if 0<=yy<H and 0<=xx<W and lab[yy,xx]==c: pins.append(p["pin"])
        items.append(dict(x=round(x,2),y=round(y,2),area_mm2=round(ar,2),
                          bbox=[round(st[c,0]*RES,2),round(st[c,1]*RES,2),round(st[c,2]*RES,2),round(st[c,3]*RES,2)],
                          pins=pins[:8]))
    items.sort(key=lambda z:-z["area_mm2"])
    islands[n]=items[:25]

out=dict(net_layer=net_layer,inferred_planes=scores,paths=paths,bridges=bridges,tracks=tracks,islands=islands)
json.dump(out,open(a.out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("Wrote",a.out)
print("\nTRACK widths:")
for n,v in tracks.items(): print(" ",n,{k:(d["ap"],d["count"]) for k,d in v.items()})
print("\nBRIDGES (R=1):")
for n,v in bridges.items(): print(" ",n,[(c["x"],c["y"],c["short_mm"],c["long_mm"],c["split"]) for c in v["R1.0"]["top"][:8]])
print("\nISLANDS with power pins:")
for n,v in islands.items():
    pi=[z for z in v if z["pins"]]
    print(" ",n,"count",len(v),"with pins",len(pi),pi[:5])
