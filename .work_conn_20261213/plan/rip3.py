import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router3 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_v3.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
# rebuild occupancy
R.occ=[set() for _ in range(R.NL)]
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1): R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
def rip_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
            R.occ[lay].discard((ix,iy))
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): R.occ[lay].discard((ix+dx,iy+dy))
for e in plan:
    if not e["failed"]: occupy_entry(e)
def install(net,segs,vias):
    w=10 if net in ("+5V","+VLED","GND") else 6
    e={"net":net,"width":w,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    by[net]=e; return e
def blockers(net,k=12):
    ends=R.NETS.get(net) or []
    if not ends: return []
    xs=[e["x"] for e in ends]; y0=min(e["y"] for e in ends); x0,x1=min(xs),max(xs)
    scored=[]
    for n,e in by.items():
        if e["failed"] or n==net: continue
        hit=sum(1 for ln in e["lines"] if max(ln["X1"],ln["X2"])>=x0-100 and min(ln["X1"],ln["X2"])<=x1+100 and abs(ln["Y1"]-y0)<800)
        if hit: scored.append((-hit,n))
    scored.sort(); return [n for _,n in scored[:k]]
failed=[e["net"] for e in plan if e["failed"]]
print("retry:",len(failed),flush=True)
still=[]
for net in failed:
    ends=R.NETS.get(net)
    if not ends: still.append(net); continue
    segs,vias=R.route_net(net,ends)
    if segs is not None: install(net,segs,vias); print("direct-ok",net,flush=True); continue
    bl=blockers(net,12); saved={b:by.get(b) for b in bl}
    for b in bl:
        if b in by and not by[b]["failed"]:
            rip_entry(by[b]); by[b]={"net":b,"width":by[b]["width"],"lines":[],"vias":[],"failed":True}
    segs,vias=R.route_net(net,ends)
    if segs is not None:
        install(net,segs,vias); print("rip-ok",net,"ripped",len(bl),flush=True)
        for b in bl:
            s2,v2=R.route_net(b,R.NETS[b]) if b in R.NETS else (None,None)
            if s2 is not None: install(b,s2,v2)
            else: still.append(b); print("  lost",b,flush=True)
    else:
        for b in bl:
            if saved.get(b) and not saved[b]["failed"]:
                by[b]=saved[b]; occupy_entry(saved[b])
        still.append(net); print("still-fail",net,flush=True)
print("still:",len(still),still,flush=True)
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_v3.json","w",encoding="utf-8"))
print("routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",sum(1 for e in by.values() if e["failed"]))
