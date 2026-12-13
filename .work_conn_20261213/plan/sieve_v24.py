import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v24.json",encoding="utf-8"))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
padbynet=collections.defaultdict(list); allpads=[]
for ds,info in live.items():
    for p in info["pads"]:
        padbynet[p.get("net") or ""].append((ds,p["x"],p["y"])); allpads.append((p.get("net") or "",p["x"],p["y"]))
vias_all=[]
for e in plan:
    if e["failed"]: continue
    for vx,vy in e["vias"]: vias_all.append((e["net"],vx,vy))
def via_bad(n1,vx,vy):
    for ds,px,py in padbynet.get(n1,[]):
        if math.hypot(vx-px,vy-py)<49.31: return ("ownpad",ds,round(math.hypot(vx-px,vy-py),1))
    for n2,px,py in allpads:
        if n2!=n1 and math.hypot(vx-px,vy-py)-10-31.5<6.0: return ("otherpad",n2)
    for e in plan:
        if e["failed"] or e["net"]==n1: continue
        for ln in e["lines"]:
            if seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)<19.0: return ("track",e["net"])
    for n2,ox,oy in vias_all:
        if n2!=n1 and math.hypot(vx-ox,vy-oy)<26.0: return ("via-via",n2)
    return None
badnets=set(); badvias=[]
for e in plan:
    if e["failed"]: continue
    for vx,vy in e["vias"]:
        r=via_bad(e["net"],vx,vy)
        if r: badvias.append((e["net"],vx,vy,r)); badnets.add(e["net"])
print("bad vias:",len(badvias),"bad nets:",len(badnets))
print(collections.Counter(r[0] for *_,r in badvias))
for b in badvias[:20]: print(b)
json.dump({"badnets":sorted(badnets),"badvias":badvias},open(r".work_conn_20261213/plan/sieve_v24_bad.json","w",encoding="utf-8"),ensure_ascii=False)
