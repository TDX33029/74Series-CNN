import json,math,collections,sys
pf=sys.argv[1]
plan=json.load(open(pf,encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
BX0,BX1,BY0,BY1=0,12598.4252,-3937.0079,0
PADS=[]
for ds,info in live.items():
    for p in info["pads"]:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        PADS.append((ds,p.get("net") or "",p["x"],p["y"],max(w,h)/2))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def seg_seg(a,b,c,d): return min(seg_pt(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt(c[0],c[1],d[0],d[1],b[0],b[1]),seg_pt(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt(a[0],a[1],b[0],b[1],d[0],d[1]))
VR=7.0; HR=6.0
bynet=collections.defaultdict(list)
for r in PADS: bynet[r[1]].append(r)
# bucket pads
bucket={}
for r in PADS: bucket.setdefault((int(r[2]//300),int(r[3]//300)),[]).append(r)
def nearby(x,y,rad=300):
    out=[]
    for bx in range(int((x-rad)//300),int((x+rad)//300)+1):
        for by in range(int((y-rad)//300),int((y+rad)//300)+1):
            out+=bucket.get((bx,by),[])
    return out
errs=collections.Counter(); badnets=set(); examples=[]
def err(cat,net,detail):
    errs[cat]+=1; badnets.add(net)
    if len(examples)<25: examples.append((cat,net,detail))
# per-layer segs for track-track
bylayer=collections.defaultdict(list)
vias_all=[]
for e in plan:
    if e["failed"]: continue
    for ln in e["lines"]: bylayer[ln["Layer"]].append((e["net"],e["width"],ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]))
    for vx,vy in e["vias"]: vias_all.append((e["net"],vx,vy))
# track checks
for e in plan:
    if e["failed"]: continue
    net=e["net"]; half=e["width"]/2
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        # outline: segment inside rect inset
        inset=half+11.81
        if min(x1,x2)<BX0+inset or max(x1,x2)>BX1-inset or min(y1,y2)<BY0+inset or max(y1,y2)>BY1-inset:
            err("outline-track",net,(x1,y1,x2,y2,lay))
        mx,my=(x1+x2)/2,(y1+y2)/2
        for rec in nearby(mx,my,400):
            if rec[1]==net: continue
            d=seg_pt(x1,y1,x2,y2,rec[2],rec[3])-rec[4]-half
            if d<6.0: err("track-pad",net,(round(d,2),rec[0],rec[1]))
        for n2,vx,vy in vias_all:
            if n2==net: continue
            if abs(vx-mx)>max(abs(x2-x1),abs(y2-y1))/2+80 or abs(vy-my)>max(abs(x2-x1),abs(y2-y1))/2+80: continue
            cd=seg_pt(x1,y1,x2,y2,vx,vy)
            if cd-VR-half<6.0: err("track-via14",net,(round(cd-VR-half,2),n2))
            if cd-HR-half<7.0: err("hole-track",net,(round(cd-HR-half,2),n2))
# via-via & via-pad & via outline
for i,(n1,x1,y1) in enumerate(vias_all):
    if x1<BX0+18.81 or x1>BX1-18.81 or y1<BY0+18.81 or y1>BY1-18.81:
        err("outline-via",n1,(x1,y1))
    for rec in nearby(x1,y1,300):
        if rec[1]==n1: continue
        cd=math.hypot(x1-rec[2],y1-rec[3])
        if cd-VR-rec[4]<6.0: err("via-pad",n1,(round(cd-VR-rec[4],2),rec[0],rec[1]))
    for n2,x2,y2 in vias_all[i+1:]:
        if n1==n2: continue
        cd=math.hypot(x1-x2,y1-y2)
        if cd<80:
            if cd-2*VR<6.0: err("via-via14",n1,(round(cd,1),n2))
            if cd-2*HR<11.81: err("hole-hole",n1,(round(cd,1),n2))
# track-track (grid bucket by midpoint)
for lay,lst in bylayer.items():
    grid=collections.defaultdict(list)
    for idx,s in enumerate(lst): grid[(int((s[2]+s[4])/2//400),int((s[3]+s[5])/2//400))].append(idx)
    for i,(n1,w1,x1,y1,x2,y2) in enumerate(lst):
        cx,cy=(x1+x2)/2,(y1+y2)/2
        for gx in range(int(cx//400)-2,int(cx//400)+3):
            for gy in range(int(cy//400)-2,int(cy//400)+3):
                for j in grid.get((gx,gy),[]):
                    if j<=i: continue
                    n2,w2,a,b,c,d2=lst[j]
                    if n1==n2: continue
                    if max(x1,x2)<min(a,c)-60 or max(a,c)<min(x1,x2)-60 or max(y1,y2)<min(b,d2)-60 or max(b,d2)<min(y1,y2)-60: continue
                    dist=seg_seg((x1,y1),(x2,y2),(a,b),(c,d2))-(w1+w2)/2
                    if dist<6.0: err("track-track",n1,(round(dist,2),n2,lay))
print(pf)
print("errs:",dict(errs),"total:",sum(errs.values()))
print("bad nets:",len(badnets))
for x in examples: print(x)
json.dump({"errs":dict(errs),"bad":sorted(badnets)},open(pf+".chk14.json","w",encoding="utf-8"),ensure_ascii=False)
