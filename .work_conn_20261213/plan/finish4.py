import json,sys
sys.path.insert(0,r".work_conn_20261213/plan")
import router2 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_final.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
R.occ=[set() for _ in range(R.NL)]
by={}
for e in plan:
    by[e["net"]]=e
    if e["failed"]: continue
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1): R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
for ds,info in live.items():
    if ds.startswith("J"): continue
    for p in info["pads"]: R.PAD[(R.gx(p["x"]),R.gy(p["y"]))]=p.get("net") or ""
capplus={}; capminus={}
for cap in tg:
    for p in live[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
def try_cluster(rail,conn,mode):
    pads=[p for p in live[conn]["pads"] if (p.get("net") or "")==rail]
    caps=[c for c,v in tg.items() if v["conn"]==conn and v["rail"]==rail]
    if mode=="pin9only":
        eps=[{"x":p["x"],"y":p["y"]} for p in pads]+[{"x":capplus[c][0],"y":capplus[c][1]} for c in caps]
    elif mode=="nearest":
        # route cap plus -> nearest rail pad only; other rail pads of same conn connect via shared +5V net already? No: pads must all connect. Route MST but cap LAST (order by dist to cap)
        cp=[{"x":capplus[c][0],"y":capplus[c][1]} for c in caps]
        pp=[{"x":p["x"],"y":p["y"]} for p in pads]
        pp.sort(key=lambda e:min((e["x"]-c["x"])**2+(e["y"]-c["y"])**2 for c in cp))
        eps=cp+pp
    else:
        eps=[{"x":p["x"],"y":p["y"]} for p in pads]+[{"x":capplus[c][0],"y":capplus[c][1]} for c in caps]
    return R.route_net(rail,eps)
for rail,conn in (("+5V","J20403"),("+5V","J20404")):
    for mode in ("pin9only","nearest"):
        segs,vias=try_cluster(rail,conn,mode)
        print(rail,conn,mode,"->",None if segs is None else len(segs))
        if segs is not None:
            e=by[rail]; e["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]; e["vias"]+=[[x,y] for x,y in vias]
            for l,a,b,c,d in segs:
                n=max(abs(c-a),abs(d-b))//R.STEP+1
                for i in range(n+1): R.occupy(R.gx(a+(c-a)*i/max(n,1)),R.gy(b+(d-b)*i/max(n,1)),l)
            for vx,vy in vias:
                for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
            break
# GND failed conns: route cap-minus -> nearest GND pad only (pins interlink via other routed GND? other GND pads of failed conn would dangle -> also chain pads nearest-neighbor). Try MST over pads+minuses with nearest-first ordering by reordering ends sorted by x (route_net sorts by x already). Try: route each cap minus to nearest pad, then chain pads row-wise.
for conn in ("J20101","J20411","J21001","J21102"):
    gpads=[(p["x"],p["y"]) for p in live[conn]["pads"] if (p.get("net") or "")=="GND"]
    ends=[{"x":x,"y":y} for x,y in gpads]
    for cap,v in tg.items():
        if v["conn"]==conn: ends.append({"x":capminus[cap][0],"y":capminus[cap][1]})
    segs,vias=R.route_net("GND",ends)
    print("GND",conn,"retry ->",None if segs is None else len(segs))
    if segs is not None:
        e=by["GND"]; e["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]; e["vias"]+=[[x,y] for x,y in vias]
        for l,a,b,c,d in segs:
            n=max(abs(c-a),abs(d-b))//R.STEP+1
            for i in range(n+1): R.occupy(R.gx(a+(c-a)*i/max(n,1)),R.gy(b+(d-b)*i/max(n,1)),l)
        for vx,vy in vias:
            for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_final.json","w",encoding="utf-8"))
print("saved. routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",[e["net"] for e in by.values() if e["failed"]])
