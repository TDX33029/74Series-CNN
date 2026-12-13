import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router17 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_v17c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
R.occ=[set() for _ in range(R.NL)]; R.via_cells={}
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        R.via_cells[(R.gx(vx),R.gy(vy))]=e["net"]
def rip_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occ[lay].discard((R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1))))
    for vx,vy in e["vias"]:
        R.via_cells.pop((R.gx(vx),R.gy(vy)),None)
for e in plan:
    if not e["failed"]: occupy_entry(e)
def install(net,segs,vias):
    w=10 if net in ("GND","+5V","+VLED") else 6
    e={"net":net,"width":w,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    by[net]=e; return e
def blockers(net,k=10):
    ends=R.NETS.get(net) or []
    if not ends: return []
    xs=[e["x"] for e in ends]; x0,x1=min(xs),max(xs); y0=min(e["y"] for e in ends)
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
    if net in ("GND","+5V","+VLED"):
        still.append(net); continue
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None:
        install(net,segs,vias); print("direct-ok",net,flush=True); continue
    bl=blockers(net,10); saved={b:by.get(b) for b in bl}
    for b in bl:
        if b in by and not by[b]["failed"]:
            rip_entry(by[b]); by[b]={"net":b,"width":by[b]["width"],"lines":[],"vias":[],"failed":True}
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None:
        install(net,segs,vias); print("rip-ok",net,flush=True)
        for b in bl:
            s2,v2=R.route_net(b,R.NETS[b]) if b in R.NETS else (None,None)
            if s2 is not None: install(b,s2,v2)
            else: still.append(b); print("  lost",b,flush=True)
    else:
        for b in bl:
            if saved.get(b) and not saved[b]["failed"]:
                by[b]=saved[b]; occupy_entry(saved[b])
        still.append(net); print("still-fail",net,flush=True)
print("signal still:",len(still),still,flush=True)
# power redo (clusters) - keep existing partial lines, add missing conns only
live=R.LIVE
tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
capplus={}; capminus={}
for cap in tg:
    for p in live[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
pf=[]
for rail in ("+5V","+VLED"):
    e=by.get(rail)
    if e is None: continue
    # find which conns already covered: approximate by attempting each conn; route_net will fail if pads already occupied by same net? occ has own lines cells -> blocked. Skip conns whose pads already reached: check lines near pads
    for conn in sorted(set(v["conn"] for v in tg.values())):
        eps=[{"conn":conn,"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")==rail]
        for cap,v in tg.items():
            if v["conn"]==conn and v["rail"]==rail: eps.append({"conn":conn,"x":capplus[cap][0],"y":capplus[cap][1]})
        # quick reach test: any line endpoint within 40mil of a pad of this conn+rail?
        covered=False
        for ln in e["lines"]:
            for ep in eps:
                if abs(ln["X1"]-ep["x"])<40 and abs(ln["Y1"]-ep["y"])<40: covered=True
        if covered: continue
        segs,vias=R.route_net(rail,eps)
        if segs is None: pf.append((rail,conn)); continue
        e["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]
        e["vias"]+=[[x,y] for x,y in vias]
        e["failed"]=False
        print("power add-ok",rail,conn,flush=True)
for conn in sorted(set(v["conn"] for v in tg.values())):
    e=by.get("GND")
    ends=[{"conn":conn,"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")=="GND"]
    for cap,v in tg.items():
        if v["conn"]==conn: ends.append({"conn":conn,"x":capminus[cap][0],"y":capminus[cap][1]})
    covered=False
    for ln in e["lines"]:
        for ep in ends[:3]:
            if abs(ln["X1"]-ep["x"])<40 and abs(ln["Y1"]-ep["y"])<40: covered=True
    if covered: continue
    segs,vias=R.route_net("GND",ends)
    if segs is None: pf.append(("GND",conn)); continue
    e["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]
    e["vias"]+=[[x,y] for x,y in vias]
    e["failed"]=False
    print("power add-ok GND",conn,flush=True)
print("power fails:",pf,flush=True)
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_v17r_raw.json","w",encoding="utf-8"))
print("saved routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",sum(1 for e in by.values() if e["failed"]))
