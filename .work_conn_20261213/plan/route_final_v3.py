import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router3 as R
live=R.LIVE; tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
# order: all signal nets (len>=2) longest-span first; power after signal (they occupy little)
items=[]
for net,ends in R.NETS.items():
    if len(ends)<2: continue
    xs=[e["x"] for e in ends]; items.append((max(xs)-min(xs),net))
items.sort(reverse=True)
plan={}; t0=time.time()
for i,(span,net) in enumerate(items):
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None:
        plan[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
    else:
        plan[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    if (i+1)%50==0: print(f"{i+1}/{len(items)} failed={sum(1 for e in plan.values() if e['failed'])} t={time.time()-t0:.0f}s",flush=True)
print("signal done failed:",[e["net"] for e in plan.values() if e["failed"]],flush=True)
# power: +5V/+VLED clusters per conn; GND per-conn MST (pads+capminuses)
capplus={}; capminus={}
for cap in tg:
    for p in live[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
for rail in ("+5V","+VLED"):
    lines=[]; vias_all=[]; fails=[]
    for conn in sorted(set(v["conn"] for v in tg.values())):
        eps=[{"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")==rail]
        for cap,v in tg.items():
            if v["conn"]==conn and v["rail"]==rail: eps.append({"x":capplus[cap][0],"y":capplus[cap][1]})
        segs,vias=R.route_net(rail,eps)
        if segs is None: fails.append(conn); continue
        lines+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs]; vias_all+=[[x,y] for x,y in vias]
    plan[rail]={"net":rail,"width":10,"lines":lines,"vias":vias_all,"failed":False}
    print(rail,"fails:",fails,"lines:",len(lines),flush=True)
lines=[]; vias_all=[]; gfail=[]
for conn in sorted(set(v["conn"] for v in tg.values())):
    ends=[{"x":p["x"],"y":p["y"]} for p in live[conn]["pads"] if (p.get("net") or "")=="GND"]
    for cap,v in tg.items():
        if v["conn"]==conn: ends.append({"x":capminus[cap][0],"y":capminus[cap][1]})
    segs,vias=R.route_net("GND",ends)
    if segs is None: gfail.append(conn); continue
    lines+=[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs]; vias_all+=[[x,y] for x,y in vias]
plan["GND"]={"net":"GND","width":10,"lines":lines,"vias":vias_all,"failed":False}
print("GND fails:",gfail,"lines:",len(lines),flush=True)
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_v3.json","w",encoding="utf-8"))
print("TOTAL routed:",sum(1 for e in plan.values() if not e["failed"]),"failed:",sum(1 for e in plan.values() if e["failed"]),"segs:",sum(len(e['lines']) for e in plan.values()),"vias:",sum(len(e['vias']) for e in plan.values()))
