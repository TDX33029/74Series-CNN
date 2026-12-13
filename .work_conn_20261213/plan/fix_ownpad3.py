import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v23.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
padbynet=collections.defaultdict(list); allpads=[]
for ds,info in live.items():
    for p in info["pads"]:
        padbynet[p.get("net") or ""].append((ds,p["x"],p["y"])); allpads.append((p.get("net") or "",p["x"],p["y"]))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def on_seg(px,py,ln): return seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],px,py)<=0.01
def connected(e):
    parent={}
    def find(k):
        parent.setdefault(k,k)
        while parent[k]!=k:
            parent[k]=parent[parent[k]]; k=parent[k]
        return k
    def union(a,b):
        parent.setdefault(a,a); parent.setdefault(b,b)
        ra,rb=find(a),find(b)
        if ra!=rb: parent[ra]=rb
    if not e["lines"]: return False
    for ln in e["lines"]: union((ln["X1"],ln["Y1"],ln["Layer"]),(ln["X2"],ln["Y2"],ln["Layer"]))
    vt={(v[0],v[1]) for v in e["vias"]}
    pts=collections.defaultdict(list)
    for ln in e["lines"]:
        for p in [(ln["X1"],ln["Y1"],ln["Layer"]),(ln["X2"],ln["Y2"],ln["Layer"])]:
            if (p[0],p[1]) in vt: pts[(p[0],p[1])].append(p)
    for k,v in pts.items():
        for q in v[1:]: union(v[0],q)
    return len({find((ln["X1"],ln["Y1"],ln["Layer"])) for ln in e["lines"]})==1
def via_bad(n1,vx,vy,plan):
    for px,py in padbynet.get(n1,[]):
        if math.hypot(vx-px[0] if False else vx-px,vy-py)<49.31: pass
    return None
# simpler checks inline below
bucket={}
for rec in allpads: bucket.setdefault((int(rec[1]//300),int(rec[2]//300)),[]).append(rec)
def pad_min(x,y):
    m=1e18
    for bx in range(int((x-80)//300),int((x+80)//300)+1):
        for by in range(int((y-80)//300),int((y+80)//300)+1):
            for net,px,py in bucket.get((bx,by),[]):
                d=math.hypot(x-px,y-py)
                if d<m: m=d
    return m
def track_bad_via(n1,vx,vy,skip_vias):
    for e in plan:
        if e["failed"] or e["net"]==n1: continue
        for ln in e["lines"]:
            if seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)<19.0: return True
    for (n2,ox,oy) in skip_vias:
        if n2!=n1 and math.hypot(vx-ox,vy-oy)<26.0: return True
    return False
moved=0; unfixable=set()
vias_all=[]
for e in plan:
    if not e["failed"]:
        for vx,vy in e["vias"]: vias_all.append((e["net"],vx,vy))
for e in plan:
    if e["failed"]: continue
    net=e["net"]
    for vi in range(len(e["vias"])):
        vx,vy=e["vias"][vi]
        own_bad=any(math.hypot(vx-px,vy-py)<49.31 for _,px,py in padbynet.get(net,[]))
        if not own_bad: continue
        # candidates: points along this net's segments (grid sampled) within 100mil, sorted by dist
        cands=set()
        STEP=25
        for ln in e["lines"]:
            x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]
            n=int(max(abs(x2-x1),abs(y2-y1),1)//STEP)+1
            for i in range(n+1):
                px=x1+(x2-x1)*i/max(n,1); py=y1+(y2-y1)*i/max(n,1)
                if math.hypot(px-vx,py-vy)<=100: cands.add((px,py))
        others=[t for t in vias_all if not (t[0]==net and t[1]==vx and t[2]==vy)]
        ok=None
        for (cx,cy) in sorted(cands,key=lambda c: math.hypot(c[0]-vx,c[1]-vy)):
            if (cx,cy)==(vx,vy): continue
            if pad_min(cx,cy)<49.31: continue
            if track_bad_via(net,cx,cy,others): continue
            e["vias"][vi]=[cx,cy]
            if connected(e): ok=(cx,cy); break
            e["vias"][vi]=[vx,vy]
        if ok:
            moved+=1
            vias_all=[(n,(ok[0] if (n==net and x==vx and y==vy) else x),(ok[1] if (n==net and x==vx and y==vy) else y)) for (n,x,y) in vias_all]
        else:
            unfixable.add(net)
print("moved:",moved,"unfixable nets:",len(unfixable),sorted(unfixable)[:20])
for e in plan:
    if e["net"] in unfixable:
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v23d.json","w",encoding="utf-8"))
sig=[e for e in plan if e["net"] not in ("GND","+5V","+VLED")]
print("signal routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
failed=sorted(e["net"] for e in sig if e["failed"])
json.dump(failed,open(r".work_conn_20261213/plan/failed_final_v23.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
