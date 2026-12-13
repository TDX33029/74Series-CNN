import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router2 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_signal_v3.json",encoding="utf-8"))
live4=json.load(open(r".work_conn_20261213/plan/pads_live4.json",encoding="utf-8"))
tg=json.load(open(r".work_conn_20261213/plan/cap_pad_targets.json",encoding="utf-8"))
# rebuild occupancy from v3 routed nets
R.occ=[set() for _ in range(R.NL)]
oknets={}
for e in plan:
    if e["failed"]: continue
    oknets[e["net"]]=e
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
# add cap pads to PAD map (router2 PAD currently connector pads only from pads_live.json)
for ds,info in live4.items():
    if ds.startswith("J"): continue
    for p in info["pads"]:
        R.PAD[(R.gx(p["x"]),R.gy(p["y"]))]=p.get("net") or ""
# --- remaining 33 signal nets: rip-and-retry with 16 blockers ---
failed=[e["net"] for e in plan if e["failed"]]
print("sig remaining:",len(failed))
def install(net,segs,vias):
    e={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    oknets[net]=e; return e
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
def rip_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
            R.occ[lay].discard((ix,iy))
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                R.occ[lay].discard((ix+dx,iy+dy))
def blockers(net,k=16):
    ends=R.NETS[net]; xs=[e["x"] for e in ends]; ys=[e["y"] for e in ends]
    x0,x1,y0=min(xs),max(xs),min(ys)
    scored=[]
    for n,e in oknets.items():
        hit=0
        for ln in e["lines"]:
            if max(ln["X1"],ln["X2"])>=x0-100 and min(ln["X1"],ln["X2"])<=x1+100 and abs(ln["Y1"]-y0)<800: hit+=1
        if hit: scored.append((-hit,n))
    scored.sort(); return [n for _,n in scored[:k]]
still=[]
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
print("signal still failed:",len(still),still)
# --- power nets per connector cluster ---
# endpoints: connector power pads (from live4 J pads) + cap pads (tg). Route per (rail,conn) cluster then merge.
clusters={}  # (rail,conn) -> list of {x,y}
for ds,info in live4.items():
    for p in info["pads"]:
        net=p.get("net") or ""
        if net in ("+5V","+VLED","GND"):
            clusters.setdefault((net,ds),[]).append({"x":p["x"],"y":p["y"]})
power={}  # rail -> {"lines":[],"vias":[]}
pfail=[]
for (rail,conn),eps in sorted(clusters.items()):
    # append cap terminal for this rail+conn (both +5V cap and +VLED cap have GND minus)
    for cap,v in tg.items():
        if v["conn"]!=conn: continue
        if rail==v["rail"]: eps=eps+[{"x":v["plus"][0],"y":v["plus"][1]}]
        if rail=="GND": eps=eps+[{"x":v["minus"][0],"y":v["minus"][1]}]
    segs,vias=R.route_net(rail,eps) if rail!="GND" else (None,None)
    if rail=="GND":
        # GND: route cap minus -> nearest GND pad of same conn only (avoid routing whole GND mesh)
        continue
    if segs is None:
        pfail.append((rail,conn)); print("power FAIL",rail,conn,len(eps)); continue
    power.setdefault(rail,{"lines":[],"vias":[]})
    power[rail]["lines"]+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]
    power[rail]["vias"]+=[[x,y] for x,y in vias]
# GND stubs: cap minus -> nearest GND pad same conn (2-pad)
gndlines=[]; gndvias=[]
for cap,v in tg.items():
    conn=v["conn"]
    gpads=[p for p in live4[conn]["pads"] if (p.get("net") or "")=="GND"]
    mx,my=v["minus"]
    best=min(gpads,key=lambda p:(p["x"]-mx)**2+(p["y"]-my)**2)
    segs,vias=R.route_net("GND",[{"x":mx,"y":my},{"x":best["x"],"y":best["y"]}])
    if segs is None:
        pfail.append(("GND",cap)); continue
    gndlines+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs]
    gndvias+=[[x,y] for x,y in vias]
print("power +5V lines:",len(power.get("+5V",{}).get("lines",[])),"VLED lines:",len(power.get("+VLED",{}).get("lines",[])),"GND stub lines:",len(gndlines),"pfail:",len(pfail),pfail[:10])
out=list(oknets.values())
for rail in ("+5V","+VLED"):
    if rail in power: out.append({"net":rail,"width":10,"lines":power[rail]["lines"],"vias":power[rail]["vias"],"failed":False})
out.append({"net":"GND","width":10,"lines":gndlines,"vias":gndvias,"failed":False})
for n in still: out.append({"net":n,"width":6,"lines":[],"vias":[],"failed":True})
json.dump(out,open(r".work_conn_20261213/plan/plan_final.json","w",encoding="utf-8"))
json.dump({"sig_failed":still,"power_failed":pfail},open(r".work_conn_20261213/plan/plan_final_failed.json","w",encoding="utf-8"),ensure_ascii=False)
print("FINAL routed nets:",sum(1 for e in out if not e["failed"]),"failed:",sum(1 for e in out if e["failed"]),"total seg:",sum(len(e["lines"]) for e in out),"vias:",sum(len(e["vias"]) for e in out))
