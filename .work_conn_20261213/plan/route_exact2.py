import json,sys,time,math
sys.path.insert(0,r".work_conn_20261213/plan")
import exact_router2 as R
items=[]
for net,ends in R.NETS.items():
    if len(ends)<2: continue
    if net in ("GND","+5V","+VLED"): continue
    xs=[e["x"] for e in ends]; ys=[e["y"] for e in ends]
    span=max(xs)-min(xs)+max(ys)-min(ys)
    items.append((span,net))
items.sort()  # short escape nets first
plan={e["net"]:e for e in json.load(open(r".work_conn_20261213/plan/plan_final_v28.json",encoding="utf-8"))}
t0=time.time()
for i,(span,net) in enumerate(items):
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None: plan[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
    else: plan[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    if (i+1)%25==0: print(f"{i+1}/{len(items)} failed={sum(1 for e in plan.values() if e.get('failed'))} t={time.time()-t0:.0f}s",flush=True)
for rail in ("GND","+5V","+VLED"):
    plan[rail]={"net":rail,"width":10,"lines":[],"vias":[],"failed":True}
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_exact2_raw.json","w",encoding="utf-8"))
sig=[e for e in plan.values() if e["net"] not in ("GND","+5V","+VLED")]
print("TOTAL routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
import collections
print("layers:",dict(sorted(collections.Counter(ln['Layer'] for e in sig if not e['failed'] for ln in e['lines']).items())))
