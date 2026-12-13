import json,collections,math,sys
pf=sys.argv[1] if len(sys.argv)>1 else r".work_conn_20261213/plan/plan_v3.json"
plan=json.load(open(pf,encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
pads=[]
for ds,info in live.items():
    for p in info["pads"]:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        pads.append((ds,p["padNumber"],p.get("net") or "",p["x"],p["y"],max(w,h)/2))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def seg_seg(a,b,c,d): return min(seg_pt(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt(c[0],c[1],d[0],d[1],b[0],b[1]),seg_pt(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt(a[0],a[1],b[0],b[1],d[0],d[1]))
bynet=collections.defaultdict(list)
for r in pads: bynet[r[2]].append(r)
errs=[]; reach={}
segs_by_layer=collections.defaultdict(list)
for e in plan:
    if e["failed"]: continue
    net=e["net"]; w=e["width"]; reached=set()
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        segs_by_layer[lay].append((net,w,x1,y1,x2,y2))
        for rec in bynet.get(net,[]):
            if seg_pt(x1,y1,x2,y2,rec[3],rec[4])<=rec[5]+2: reached.add(rec[0]+"."+rec[1])
    for vx,vy in e["vias"]:
        for rec in bynet.get(net,[]):
            if math.hypot(vx-rec[3],vy-rec[4])<=rec[5]+13: reached.add(rec[0]+"."+rec[1])
    total=len(bynet.get(net,[])); reach[net]=(len(reached),total)
# track-pad: TH pads break all layers; SMD (cap, layer2 pads) only L2(plan idx1). Approx: J=TH all; C=SMD only layer idx1.
def pad_layers(ds): return range(6) if ds.startswith("J") else (1,)
pad_by_layer=collections.defaultdict(list)
for r in pads:
    for L in pad_layers(r[0]): pad_by_layer[L].append(r)
tp=0; worst=99
for lay,lst in segs_by_layer.items():
    pl=pad_by_layer[lay]
    # coarse grid for speed: index pads by 200mil cells
    grid=collections.defaultdict(list)
    for r in pl: grid[(int(r[3]//250),int(r[4]//250))].append(r)
    for net,w,x1,y1,x2,y2 in lst:
        half=w/2
        for gx in range(int(min(x1,x2)//250)-1,int(max(x1,x2)//250)+2):
            for gy in range(int(min(y1,y2)//250)-1,int(max(y1,y2)//250)+2):
                for rec in grid.get((gx,gy),[]):
                    if rec[2]==net: continue
                    d=seg_pt(x1,y1,x2,y2,rec[3],rec[4])-rec[5]-half
                    if d<worst: worst=d
                    if d<9.9:
                        tp+=1
                        if tp<=15: print(f" track-pad {d:.2f} {net} vs {rec[0]}.{rec[1]}({rec[2]}) L{lay}")
print("track-pad errs(<9.9):",tp,"worst:",round(worst,2))
tt=0; worst2=99
for lay,lst in segs_by_layer.items():
    grid=collections.defaultdict(list)
    for idx,s in enumerate(lst): grid[(int((s[2]+s[4])/2//300),int((s[3]+s[5])/2//300))].append(idx)
    for i,(n1,w1,x1,y1,x2,y2) in enumerate(lst):
        cx,cy=(x1+x2)/2,(y1+y2)/2
        for gx in (int(cx//300)-2,int(cx//300)-1,int(cx//300),int(cx//300)+1,int(cx//300)+2):
            for gy in (int(cy//300)-2,int(cy//300)-1,int(cy//300),int(cy//300)+1,int(cy//300)+2):
                for j in grid.get((gx,gy),[]):
                    if j<=i: continue
                    n2,w2,a,b,c,d2=lst[j]
                    if n1==n2: continue
                    if max(x1,x2)<min(a,c)-60 or max(a,c)<min(x1,x2)-60 or max(y1,y2)<min(b,d2)-60 or max(b,d2)<min(y1,y2)-60: continue
                    dist=seg_seg((x1,y1),(x2,y2),(a,b),(c,d2))-(w1+w2)/2
                    if dist<worst2: worst2=dist
                    if dist<9.9:
                        tt+=1
                        if tt<=15: print(f" track-track {dist:.2f} {n1} vs {n2} L{lay}")
print("track-track errs(<9.9):",tt,"worst:",round(worst2,2))
un={k:v for k,v in reach.items() if v[0]<v[1]}
print("unreached nets:",len(un))
for k,v in list(un.items())[:20]: print(" ",k,v)
print("failed nets:",[e['net'] for e in plan if e['failed']])
