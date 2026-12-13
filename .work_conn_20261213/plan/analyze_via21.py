import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v22.json",encoding="utf-8"))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
vias_all=[]
for e in plan:
    if e["failed"]: continue
    for vx,vy in e["vias"]: vias_all.append((e["net"],vx,vy))
cnt=collections.Counter(); ex=[]
for e in plan:
    if e["failed"]: continue
    for ln in e["lines"]:
        for n2,vx,vy in vias_all:
            if n2==e["net"]: continue
            cd=seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)
            if cd<25:
                cnt[(round(cd,1),ln["Layer"],abs(ln["X2"]-ln["X1"])==abs(ln["Y2"]-ln["Y1"]) and ln["X1"]!=ln["X2"])]+=1
                if len(ex)<6: ex.append((e["net"],ln,(n2,vx,vy),round(cd,2)))
for k,v in sorted(cnt.items()): print(k,v)
print(ex)
# own-net via to own pad distances
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
padbynet=collections.defaultdict(list)
for ds,info in live.items():
    for p in info["pads"]: padbynet[p.get("net") or ""].append((ds,p["x"],p["y"]))
cnt2=collections.Counter(); ex2=[]
for n1,vx,vy in vias_all:
    for ds,px,py in padbynet.get(n1,[]):
        cd=math.hypot(vx-px,vy-py)
        if cd<60:
            cnt2[round(cd,1)]+=1
            if cd<49.3 and len(ex2)<8: ex2.append((n1,ds,round(cd,2),(vx,vy),(px,py)))
print("--- own via to own pad dist hist (<60):")
for k in sorted(cnt2): print(k,cnt2[k])
print(ex2)
