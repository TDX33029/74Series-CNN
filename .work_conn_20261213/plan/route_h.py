import json,sys,time,collections
sys.path.insert(0,r".work_conn_20261213/plan")
import h_router as R
items=[]
for net,ends in R.NETS.items():
    if len(ends)<2: continue
    if net in ("GND","+5V","+VLED"): continue
    xs=[e["x"] for e in ends]; ys=[e["y"] for e in ends]
    items.append((max(xs)-min(xs)+max(ys)-min(ys),net))
items.sort()
plan={}
for rail in ("GND","+5V","+VLED"):
    plan[rail]={"net":rail,"width":6,"lines":[],"vias":[],"failed":True}
t0=time.time()
for i,(span,net) in enumerate(items):
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None: plan[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
    else: plan[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    if (i+1)%25==0:
        f=sum(1 for e in plan.values() if e.get("failed"))
        print(f"{i+1}/{len(items)} failedEntries={f} t={time.time()-t0:.0f}s",flush=True)
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_h_raw.json","w",encoding="utf-8"))
sig=[e for e in plan.values() if e["net"] not in ("GND","+5V","+VLED")]
print("TOTAL routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
print("layers:",dict(sorted(collections.Counter(ln['Layer'] for e in sig if not e['failed'] for ln in e['lines']).items())))
h=v=sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['Y1']==ln['Y2'])
for e in sig:
    if e['failed']: continue
    for ln in e['lines']:
        if ln['Y1']==ln['Y2']: h+=0
print("horiz segs:",sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['Y1']==ln['Y2']))
