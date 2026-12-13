import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router10 as R, livecheck as LC
plan=json.load(open(r".work_conn_20261213/plan/plan_v10.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
# 1) find bad nets (pad-clearance) via livecheck per net vs all others
bad=[]
for e in plan:
    if e["failed"]: continue
    others=LC.index_others(plan,e["net"])
    errs=LC.check_net(e,others)
    pe=[x for x in errs if x.startswith("pad")]
    if pe: bad.append(e["net"])
print("pad-bad nets:",len(bad),flush=True)
failed0=[e["net"] for e in plan if e["failed"]]
print("initially failed:",failed0,flush=True)
# 2) rebuild occupancy from good nets, re-route bad+failed with check
badset=set(bad)|set(failed0)
R.occ=[set() for _ in range(R.NL)]
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1))//R.STEP)+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
for e in plan:
    if not e["failed"] and e["net"] not in badset: occupy_entry(e)
print("occ rebuilt",flush=True)
def route_with_check(net,ends):
    snap=[set(s) for s in R.occ]
    segs,vias=R.route_net(net,ends)
    if segs is None: return None,["noroute"]
    w=10 if net in ("GND","+5V","+VLED") else 6
    entry={"net":net,"width":w,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    others=LC.index_others(list(by.values()),net)
    errs=LC.check_net(entry,others)
    if errs:
        R.occ=snap
        return None,errs[:3]
    return (segs,vias),None
still=[]
todo=sorted(badset)
# power nets: GND had 4 failed conns in v10 build but entry not failed (partial). Re-route power clusters fully:
# (handle +5V/+VLED/GND below separately; here signal only)
for i,net in enumerate(todo):
    if net in ("GND","+5V","+VLED"): continue
    ends=R.NETS.get(net)
    if not ends: still.append(net); continue
    r,errs=route_with_check(net,ends)
    if r is None:
        by[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
        still.append(net); print(f"[{i+1}/{len(todo)}] {net} STILL {errs}",flush=True)
    else:
        segs,vias=r
        by[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
        print(f"[{i+1}/{len(todo)}] {net} FIXED {len(segs)}",flush=True)
print("signal still:",len(still),still,flush=True)
# power redo: +5V/+VLED/GND per-conn clusters with check (append to existing entries by REPLACING)
live=R.LIVE
tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
capplus={}; capminus={}
for cap in tg:
    for p in live[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
# free power occupancy first
for rail in ("+5V","+VLED","GND"):
    e=by.get(rail)
    if e:
        for ln in e["lines"]:
            x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
            n=int(max(abs(x2-x1),abs(y2-y1))//R.STEP)+1
            for i in range(n+1):
                ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
                R.occ[lay].discard((ix,iy))
        by[rail]={"net":rail,"width":10,"lines":[],"vias":[],"failed":False}
pfails=[]
for rail in ("+5V","+VLED"):
    for conn in sorted(set(v["conn"] for v in tg.values())):
        eps=[{"conn":conn,"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")==rail]
        for cap,v in tg.items():
            if v["conn"]==conn and v["rail"]==rail: eps.append({"conn":conn,"x":capplus[cap][0],"y":capplus[cap][1]})
        r,errs=route_with_check(rail,eps)
        # route_with_check checks vs by (which still holds old partial power lines of OTHER rails) - fine
        if r is None: pfails.append((rail,conn,errs)); continue
        segs,vias=r
        by[rail]["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs]
        by[rail]["vias"]+=[[x,y] for x,y in vias]
for conn in sorted(set(v["conn"] for v in tg.values())):
    ends=[{"conn":conn,"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")=="GND"]
    for cap,v in tg.items():
        if v["conn"]==conn: ends.append({"conn":conn,"x":capminus[cap][0],"y":capminus[cap][1]})
    # GND route_net with net GND connects all ends MST; check vs others includes +5V/+VLED(signal) fine
    r,errs=route_with_check("GND",ends)
    if r is None: pfails.append(("GND",conn,errs)); continue
    segs,vias=r
    by["GND"]["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs]
    by["GND"]["vias"]+=[[x,y] for x,y in vias]
print("power fails:",pfails,flush=True)
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_v10r.json","w",encoding="utf-8"))
json.dump({"signal_still":still,"power_fails":[(a,b) for a,b,_ in pfails]},open(r".work_conn_20261213/plan/repair10_still.json","w",encoding="utf-8"),ensure_ascii=False)
print("saved plan_v10r routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",sum(1 for e in by.values() if e["failed"]))
