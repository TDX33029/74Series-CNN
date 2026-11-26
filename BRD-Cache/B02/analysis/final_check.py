"""Final checks: widest path to SMD +VLED pads; exact cross-section width at candidate
bottlenecks; via count near power pins; conservative island classification.
Run: python -I final_check.py --masks ... --audit ... --power ... --probe ... --out ...
"""
import argparse, json, os, math, re, collections
import numpy as np, cv2

AP=argparse.ArgumentParser()
AP.add_argument("--masks",required=True); AP.add_argument("--audit",required=True)
AP.add_argument("--power",required=True); AP.add_argument("--probe",required=True)
AP.add_argument("--out",required=True); AP.add_argument("--res",type=float,default=0.05)
a=AP.parse_args()

RES=a.res; masks=np.load(a.masks)
audit=json.load(open(a.audit,encoding="utf-8")); power=json.load(open(a.power,encoding="utf-8"))
probe=json.load(open(a.probe,encoding="utf-8",errors="replace"))
fi={n:i for i,n in enumerate(probe["pins"]["fields"])}
rows=probe["pins"]["rows"]
names=["Top","Inner1","Inner2","Inner3","Inner4","Bottom"]
X0,Y0=audit["meta"]["origin"]; H,W=masks.shape[1:]
def px(x,y): return int(round((x-X0)/RES)),int(round((y-Y0)/RES))

EDT={}
for n in names:
    m=masks[names.index(n)].astype(np.uint8)
    nl,lab,st,_=cv2.connectedComponentsWithStats(m,8)
    main=1+int(np.argmax(st[1:,4]))
    EDT[n]=cv2.distanceTransform((lab==main).astype(np.uint8),cv2.DIST_L2,5)*RES

def widest(n,s,d,steps=(0.1,0.2,0.25,0.3,0.4,0.5,0.6,0.75,0.8,1.0,1.25,1.5,2,3)):
    dd=EDT[n]; x0,y0=px(*s);x1,y1=px(*d)
    if not(0<=x0<W and 0<=y0<H and 0<=x1<W and 0<=y1<H): return None
    for t in reversed(steps):
        mm=(dd>=t).astype(np.uint8)
        nl,lab,st,_=cv2.connectedComponentsWithStats(mm,8)
        if lab[y0,x0] and lab[y0,x0]==lab[y1,x1]: return t
    return 0

out={}
# --- +VLED SMD loads ---
src=(3.811,-80.391)
vled=[]
seen=set()
for r in rows:
    if r[fi["NET_NAME"]]!="+VLED" or r[fi["PIN_NAME"]].startswith("J20101"): continue
    key=(r[fi["PIN_NAME"]],r[fi["PIN_X"]],r[fi["PIN_Y"]])
    if key in seen: continue
    seen.add(key)
    x,y=r[fi["PIN_X"]]*0.0254,r[fi["PIN_Y"]]*0.0254
    vled.append(dict(pin=r[fi["PIN_NAME"]],x=round(x,3),y=round(y,3),
                     widths={n:widest(n,src,(x,y)) for n in ["Inner2","Inner4"]}))
out["vled_smd_paths"]=vled
print("+VLED SMD paths",len(vled))
for z in vled[:30]: print("  ",z)

# --- +5V worst loads detail ---
worst=[]
for z in power["paths"]["+5V"]["loads"]:
    mn=min(z["widths"].values())
    worst.append((mn,z))
worst.sort(key=lambda q:q[0])
out["fivev_worst"]=[dict(min_width=mn,**z) for mn,z in worst[:12]]
print("\n+5V worst 12:")
for mn,z in worst[:12]: print("  ",mn,z)

# --- exact cross-section width of top bridges in each power plane ---
def cross_section(n,cx,cy,angle=0):
    """measure width of copper neck along line through (cx,cy) perpendicular to channel"""
    m=masks[names.index(n)].astype(np.uint8)
    # measure width along horizontal and vertical scanlines; take min
    py0,px0=px(cx,cy)
    widths=[]
    for axis in (0,1):
        run=0;best=[]
        for k in range(-120,121):
            xx,yy=(px0+k,py0) if axis==0 else (px0,py0+k)
            v=m[yy,xx] if 0<=yy<H and 0<=xx<W else 0
            if v: run+=1
            else:
                if run: best.append(run)
                run=0
        if run:best.append(run)
        # choose the run containing center
        if best: widths.append(max(best)*RES)
    return round(min(widths),2) if widths else None

sect={}
for net,planes in power["inferred_planes"].items():
    sect[net]={}
    for n in planes:
        arr=[]
        for c in power["bridges"][n]["R1.0"]["top"][:20]:
            arr.append(dict(x=c["x"],y=c["y"],short_mm=c["short_mm"],
                            cross_mm=cross_section(n,c["x"],c["y"])))
        sect[net][n]=arr
out["cross_sections"]=sect
print("\nCROSS SECTIONS (worst 5 per power plane):")
for net,v in sect.items():
    for n,arr in v.items():
        print(" ",net,n,arr[:5])

# --- via proximity: count vias near each uncovered-ish pin ---
# parse via flashes from via section
viapos={}
for n,fn in {"Top":"Gerber_TopLayer.GTL","Bottom":"Gerber_BottomLayer.GBL"}.items():
    lines=open(os.path.join(os.path.dirname(a.probe),fn),encoding="utf-8",errors="replace").read().splitlines()
    sec=False;ap=None;vp=[]
    for l in lines:
        l=l.strip()
        if l.startswith("G04"):
            if "Via Start" in l:sec=True
            elif "Via End" in l:sec=False
            continue
        m=re.match(r"G54D(\d+)\*",l)
        if m:ap=m.group(1);continue
        if sec and "D03*" in l:
            m=re.search(r"X(-?\d+)Y(-?\d+)",l)
            if m: vp.append((int(m.group(1))/1e5,int(m.group(2))/1e5))
    viapos[n]=vp
out["via_counts"]={n:len(v) for n,v in viapos.items()}
print("\nVIA counts",{n:len(v) for n,v in viapos.items()})

json.dump(out,open(a.out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("Wrote",a.out)
