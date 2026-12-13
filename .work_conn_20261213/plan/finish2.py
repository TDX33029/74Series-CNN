import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router2 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_signal_v3.json",encoding="utf-8"))
live5=json.load(open(r".work_conn_20261213/plan/pads_live5.json",encoding="utf-8"))
# rebuild occ from v3
R.occ=[set() for _ in range(R.NL)]
oknets={}
for e in plan:
    if e["failed"]: continue
    oknets[e["net"]]=e
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1): R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
# add cap pads (new positions) to PAD
for ds,info in live5.items():
    if ds.startswith("J"): continue
    for p in info["pads"]: R.PAD[(R.gx(p["x"]),R.gy(p["y"]))]=p.get("net") or ""
def install(net,segs,vias):
    e={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e2} for l,a,b,c,e2 in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    oknets[net]=e; return e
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
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)): R.occ[lay].discard((ix+dx,iy+dy))
def blockers(net,k=16):
    ends=R.NETS[net]; xs=[e["x"] for e in ends]; y0=min(e["y"] for e in ends)
    x0,x1=min(xs),max(xs); scored=[]
    for n,e in oknets.items():
        hit=sum(1 for ln in e["lines"] if max(ln["X1"],ln["X2"])>=x0-100 and min(ln["X1"],ln["X2"])<=x1+100 and abs(ln["Y1"]-y0)<800)
        if hit: scored.append((-hit,n))
    scored.sort(); return [n for _,n in scored[:k]]
failed=[e["net"] for e in plan if e["failed"]]
print("retry signal failed:",len(failed)); still=[]
for net in failed:
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None: install(net,segs,vias); print("direct-ok",net); continue
    bl=blockers(net,16); saved={b:oknets.get(b) for b in bl}
    for b in bl:
        if b in oknets: rip_entry(oknets.pop(b))
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None:
        install(net,segs,vias); print("rip16-ok",net)
        for b in bl:
            s2,v2=R.route_net(b,R.NETS[b])
            if s2 is not None: install(b,s2,v2)
            else: still.append(b); print("  lost",b)
    else:
        for b in bl:
            if saved.get(b): oknets[b]=saved[b]; occupy_entry(saved[b])
        still.append(net); print("still-fail",net)
print("signal still:",len(still))
# power clusters per (rail,conn): all power pads of conn + cap terminals of that conn
tg=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
# observed cap pad coords from live5
capplus={}; capminus={}
for cap in tg:
    for p in live5[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
clusters={}
for ds,info in live5.items():
    for p in info["pads"]:
        net=p.get("net") or ""
        if net in ("+5V","+VLED"):
            clusters.setdefault((net,ds),[]).append({"x":p["x"],"y":p["y"]})
pfail=[]; power={}
for (rail,conn),eps in sorted(clusters.items()):
    for cap,v in tg.items():
        if v["conn"]==conn and v["rail"]==rail:
            eps=eps+[{"x":capplus[cap][0],"y":capplus[cap][1]}]
    segs,vias=R.route_net(rail,eps)
    if segs is None: pfail.append((rail,conn)); print("power FAIL",rail,conn); continue
    power.setdefault(rail,{"lines":[],"vias":[]})
    power[rail]["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e2} for l,a,b,c,e2 in segs]
    power[rail]["vias"]+=[[x,y] for x,y in vias]
# GND: cap minus -> nearest GND pad same conn; PLUS tie all GND pads of conn to cap? GND mesh: route nearest-GND chaining per conn via MST over that conn's GND pads + cap minuses
gndlines=[]; gndvias=[]; gfail=[]
conns=sorted(set(v["conn"] for v in tg.values()))
for conn in conns:
    gpads=[(p["x"],p["y"]) for p in live5[conn]["pads"] if (p.get("net") or "")=="GND"]
    ends=[{"x":x,"y":y} for x,y in gpads]
    for cap,v in tg.items():
        if v["conn"]==conn: ends.append({"x":capminus[cap][0],"y":capminus[cap][1]})
    segs,vias=R.route_net("GND",ends)
    if segs is None: gfail.append(conn); print("GND FAIL",conn); continue
    gndlines+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e2} for l,a,b,c,e2 in segs]
    gndvias+=[[x,y] for x,y in vias]
print("power lines +5V/VLED/GND:",len(power.get("+5V",{}).get("lines",[])),len(power.get("+VLED",{}).get("lines",[])),len(gndlines),"pfail:",pfail,"gfail:",gfail)
out=list(oknets.values())
for rail in ("+5V","+VLED"):
    if rail in power: out.append({"net":rail,"width":10,"lines":power[rail]["lines"],"vias":power[rail]["vias"],"failed":False})
out.append({"net":"GND","width":10,"lines":gndlines,"vias":gndvias,"failed":False})
for n in still: out.append({"net":n,"width":6,"lines":[],"vias":[],"failed":True})
json.dump(out,open(r".work_conn_20261213/plan/plan_final.json","w",encoding="utf-8"))
json.dump({"sig_failed":still,"power_failed":pfail,"gnd_failed":gfail},open(r".work_conn_20261213/plan/plan_final_failed.json","w",encoding="utf-8"),ensure_ascii=False)
print("FINAL routed:",sum(1 for e in out if not e["failed"]),"failed:",sum(1 for e in out if e["failed"]),"segs:",sum(len(e["lines"]) for e in out),"vias:",sum(len(e["vias"]) for e in out))
