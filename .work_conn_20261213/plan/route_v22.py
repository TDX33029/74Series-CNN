import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router22 as R
live=R.LIVE
tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
# seed occupancy from already-compliant v22 plan for NON-repair nets? Full fresh route instead (simpler, consistent).
items=[]
for net,ends in R.NETS.items():
    if len(ends)<2: continue
    xs=[e["x"] for e in ends]; items.append((max(xs)-min(xs),net))
items.sort()
plan={}; t0=time.time()
for i,(span,net) in enumerate(items):
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None: plan[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
    else: plan[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    if (i+1)%50==0: print(f"{i+1}/{len(items)} failed={sum(1 for e in plan.values() if e['failed'])} t={time.time()-t0:.0f}s",flush=True)
print("signal failed:",sum(1 for e in plan.values() if e["failed"]),flush=True)
capplus={}; capminus={}
for cap in tg:
    for p in live[cap]["pads"]:
        if p["padNumber"]=="1": capplus[cap]=(p["x"],p["y"])
        else: capminus[cap]=(p["x"],p["y"])
# power rails: NO tracks (pour / user handles), mark failed so they stay off board
for rail in ("+5V","+VLED","GND"):
    plan[rail]={"net":rail,"width":10,"lines":[],"vias":[],"failed":True}
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_v22.json","w",encoding="utf-8"))
print("TOTAL routed:",sum(1 for e in plan.values() if not e["failed"]),"failed:",sum(1 for e in plan.values() if e["failed"]),"segs:",sum(len(e['lines']) for e in plan.values()),"vias:",sum(len(e['vias']) for e in plan.values()))
