import json,collections,math
plan=json.load(open(r".work_conn_20261213/plan/plan_final.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
# pad list with true size: parse shape if present else width/height (fix sliver: min<5 -> use max)
pads=[]
for ds,info in live.items():
    for p in info["pads"]:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        pads.append((ds,p["padNumber"],p.get("net") or "",p["x"],p["y"],w,h))
def seg_pt_dist(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2))
    return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def pad_clear(px,py,w,h,x1,y1,x2,y2):
    # approx pad as circle radius max(w,h)/2
    r=max(w,h)/2
    return seg_pt_dist(x1,y1,x2,y2,px,py)-r-3.0  # minus half track 6/2=3 (12/2 for power checked separately approx)
errs=[]; reach={}
# index pads by net
bynet=collections.defaultdict(list)
for rec in pads: bynet[rec[2]].append(rec)
# track-track / track-pad checks (segment-segment dist via sampling endpoints + midpoint for speed on manhattan segs)
def seg_seg(a,b,c,d):
    # manhattan segs: use min of endpoint-to-seg dists
    return min(seg_pt_dist(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt_dist(c[0],c[1],d[0],d[1],b[0],b[1]),
               seg_pt_dist(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt_dist(a[0],a[1],b[0],b[1],d[0],d[1]))
segs_by_layer=collections.defaultdict(list)
for e in plan:
    if e["failed"]: continue
    net=e["net"]; w=e["width"]
    reached=set()
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        segs_by_layer[lay].append((net,w,x1,y1,x2,y2))
        for rec in bynet.get(net,[]):
            if seg_pt_dist(x1,y1,x2,y2,rec[3],rec[4])<=max(rec[5],rec[6])/2+1: reached.add(rec[1]+":"+rec[0])
    # pad reach: via counts if pad near via
    for vx,vy in e["vias"]:
        for rec in bynet.get(net,[]):
            if math.hypot(vx-rec[3],vy-rec[4])<=max(rec[5],rec[6])/2+14: reached.add(rec[1]+":"+rec[0])
    total=len(bynet.get(net,[]))
    reach[net]=(len(reached),total)
    if total>0 and len(reached)<total:
        errs.append(f"{net}: pads reached {len(reached)}/{total}")
# track-pad clearance (only same layer matters TH pads are layer12 all layers; SMD caps L2 pads matter only L2)
# simplify: all pads all layers (TH), clearance >= 10-? track half: 3 (sig) 5 (power)
for lay,lst in segs_by_layer.items():
    for net,w,x1,y1,x2,y2 in lst:
        half=w/2
        for rec in pads:
            if rec[2]==net: continue
            d=seg_pt_dist(x1,y1,x2,y2,rec[3],rec[4])-max(rec[5],rec[6])/2-half
            if d<10.0: errs.append(f"{net}: track-pad {d:.2f} vs {rec[0]}.{rec[1]}({rec[2]}) L{lay}")
print("track-pad errs:",len(errs)); 
for s in errs[:20]: print(" ",s)
# track-track same layer >=10
tt=0
for lay,lst in segs_by_layer.items():
    for i in range(len(lst)):
        n1,w1,x1,y1,x2,y2=lst[i]
        for j in range(i+1,len(lst)):
            n2,w2,a,b,c,d2=lst[j]
            if n1==n2: continue
            if max(x1,x2)<min(a,c)-40 or max(a,c)<min(x1,x2)-40 or max(y1,y2)<min(b,d2)-40 or max(b,d2)<min(y1,y2)-40: continue
            dist=seg_seg((x1,y1),(x2,y2),(a,b),(c,d2))-(w1+w2)/2
            if dist<10.0:
                tt+=1
                if tt<=20: print(f" track-track {dist:.2f} {n1} vs {n2} L{lay}")
print("track-track errs:",tt)
unreached={k:v for k,v in reach.items() if v[0]<v[1]}
print("nets with unreached pads:",len(unreached))
for k,v in list(unreached.items())[:25]: print(" ",k,v)
json.dump({"track_pad_errs":errs,"unreached":unreached},open(r".work_conn_20261213/plan/verify_result.json","w",encoding="utf-8"),ensure_ascii=False)
