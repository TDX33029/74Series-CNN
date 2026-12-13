import json,sys,math,collections
sys.path.insert(0,r".work_conn_20261213/plan")
plan=json.load(open(r".work_conn_20261213/plan/plan_v5.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
# pad geometry: true shape from live pads (width/height with sliver fix), use rect dist approx circle r=max/2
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
def pad_layers(ds): return range(6) if ds.startswith("J") else (1,)
badnets=set(); details={}
by={e["net"]:e for e in plan}
for e in plan:
    if e["failed"]: continue
    net=e["net"]; w=e["width"]; half=w/2
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        for rec in pads:
            if rec[2]==net: continue
            if lay not in pad_layers(rec[0]): continue
            d=seg_pt(x1,y1,x2,y2,rec[3],rec[4])-rec[5]-half
            if d<10.0:
                badnets.add(net); details.setdefault(net,[]).append(round(d,2))
print("routed nets:",sum(1 for e in plan if not e["failed"]),"bad(pad-clear):",len(badnets))
print("bad list:",sorted(badnets)[:40])
json.dump({"bad":sorted(badnets),"details":{k:v[:4] for k,v in details.items()}},open(r".work_conn_20261213/plan/badnets_v5.json","w",encoding="utf-8"),ensure_ascii=False)
# also via-pad, via-track checks quick: via disc r12 vs pads/other tracks (approx via center to seg >= 12+half+10)
ve=0
segs=[]
for e in plan:
    if e["failed"]: continue
    for ln in e["lines"]: segs.append((e["net"],e["width"],ln))
for e in plan:
    if e["failed"]: continue
    for vx,vy in e["vias"]:
        for rec in pads:
            if rec[2]==e["net"]: continue
            if math.hypot(vx-rec[3],vy-rec[4])-rec[5]-12<10: ve+=1; badnets.add(e["net"])
        for n2,w2,ln in segs:
            if n2==e["net"]: continue
            if seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)-w2/2-12<10: ve+=1; badnets.add(e["net"]); break
print("via errs:",ve,"bad total now:",len(badnets))
json.dump({"bad":sorted(badnets)},open(r".work_conn_20261213/plan/badnets_v5.json","w",encoding="utf-8"),ensure_ascii=False)
