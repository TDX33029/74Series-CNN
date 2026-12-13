import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v23.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
padbynet=collections.defaultdict(list)
allpads=[]
for ds,info in live.items():
    for p in info["pads"]:
        padbynet[p.get("net") or ""].append((ds,p["x"],p["y"])); allpads.append((ds,p.get("net") or "",p["x"],p["y"]))
STEP=25; OFF=12.5
def snap(x): return OFF+round((x-OFF)/STEP)*STEP
def dist_via_pad(vx,vy,px,py): return math.hypot(vx-px,vy-py)
# For each bad via (own-net pad within 49.31): try shifting via center by one grid step (25mil) in 8 dirs,
# keeping it connected: via must lie ON one of the net's segments (endpoint or interior collinear point).
# Simplest robust: search candidate grid points along the net's segments (sampled every 25mil) that (a) are >=49.31 from ALL pads (any net), (b) within 25mil of original via, (c) removing old via & adding new keeps segments connected (it lies on a segment, and old via's layer-change sides both touch segments through it... risk: if old via is sole bridge between two layer runs, moving it breaks. We verify connectivity after).
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def on_seg(px,py,ln,tol=0.01):
    return seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],px,py)<=tol
def connected(e):
    # union endpoints; via points join layers at same xy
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
    vsegs=e["lines"]
    if not vsegs: return False
    for ln in vsegs:
        union((ln["X1"],ln["Y1"],ln["Layer"]),(ln["X2"],ln["Y2"],ln["Layer"]))
    vt={(v[0],v[1]) for v in e["vias"]}
    for ln in vsegs:
        for p in [(ln["X1"],ln["Y1"]),(ln["X2"],ln["Y2"])]:
            pass
    # join via-adjacent endpoints across layers
    pts=collections.defaultdict(list)
    for ln in vsegs:
        for p in [(ln["X1"],ln["Y1"],ln["Layer"]),(ln["X2"],ln["Y2"],ln["Layer"])]:
            if (p[0],p[1]) in vt: pts[(p[0],p[1])].append(p)
    for k,v in pts.items():
        for q in v[1:]: union(v[0],q)
    roots={find((ln["X1"],ln["Y1"],ln["Layer"])) for ln in vsegs}
    return len(roots)==1
by={e["net"]:e for e in plan}
moved=0; failed_nets=[]
# precompute all-pad bucket for speed
bucket={}
for rec in allpads: bucket.setdefault((int(rec[2]//300),int(rec[3]//300)),[]).append(rec)
def pad_min_dist(x,y):
    m=1e18
    for bx in range(int((x-80)//300),int((x+80)//300)+1):
        for by in range(int((y-80)//300),int((y+80)//300)+1):
            for ds,net,px,py in bucket.get((bx,by),[]):
                d=math.hypot(x-px,y-py)
                if d<m: m=d
    return m
for e in plan:
    if e["failed"]: continue
    net=e["net"]
    for vi in range(len(e["vias"])):
        vx,vy=e["vias"][vi]
        own=[(ds,px,py) for ds,px,py in padbynet.get(net,[]) if dist_via_pad(vx,vy,px,py)<49.31]
        if not own: continue
        # candidate points: grid points on this net's segments within 75mil of old via
        cands=set()
        for ln in e["lines"]:
            x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]
            n=int(max(abs(x2-x1),abs(y2-y1),1)//STEP)+1
            for i in range(n+1):
                px=x1+(x2-x1)*i/max(n,1); py=y1+(y2-y1)*i/max(n,1)
                if math.hypot(snap(px)-vx,snap(py)-vy)<=75: cands.add((snap(px),snap(py)))
        cands.discard((vx,vy))
        # also 8-dir single steps from old via if on segment
        for dx,dy in [(25,0),(-25,0),(0,25),(0,-25),(25,25),(25,-25),(-25,25),(-25,-25)]:
            cands.add((vx+dx,vy+dy))
        ok=None
        for (cx,cy) in sorted(cands,key=lambda c: math.hypot(c[0]-vx,c[1]-vy)):
            if pad_min_dist(cx,cy)<49.31: continue
            if not any(on_seg(cx,cy,ln) for ln in e["lines"]): continue
            oldvia=[vx,vy]
            e["vias"][vi]=[cx,cy]
            if connected(e): ok=(cx,cy); break
            e["vias"][vi]=oldvia
        if ok:
            moved+=1
        else:
            failed_nets.append(net)
# drop nets still bad (any via within 49.31 of own pad)
dropped=[]
for e in plan:
    if e["failed"]: continue
    bad=False
    for vx,vy in e["vias"]:
        for ds,px,py in padbynet.get(e["net"],[]):
            if dist_via_pad(vx,vy,px,py)<49.31: bad=True; break
        if bad: break
    if bad:
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True; dropped.append(e["net"])
print("moved vias:",moved,"dropped nets:",len(dropped))
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v23c.json","w",encoding="utf-8"))
sig=[e for e in plan if e["net"] not in ("GND","+5V","+VLED")]
print("signal routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
failed=sorted(e["net"] for e in sig if e["failed"])
json.dump(failed,open(r".work_conn_20261213/plan/failed_final_v23.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
