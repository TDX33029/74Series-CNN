import json,sys,time,collections
sys.path.insert(0,r".work_conn_20261213/plan")
import router as R
NETS=R.NETS
# order: short first (escape), then long; CLK/RESET last-ish but give them priority channels? Keep short-first proven.
items=[]
for net,ends in NETS.items():
    if len(ends)<2: continue
    xs=[e["x"] for e in ends]; span=max(xs)-min(xs)
    items.append((span,net))
items.sort()
plan=[]; failed=[]
t0=time.time()
for i,(span,net) in enumerate(items):
    width=6
    segs,vias=R.route_net(net,NETS[net],width)
    if segs is None:
        plan.append({"net":net,"width":width,"lines":[],"vias":[],"failed":True}); failed.append(net)
    else:
        plan.append({"net":net,"width":width,
          "lines":[{"Layer":lay,"X1":x1,"Y1":y1,"X2":x2,"Y2":y2} for lay,x1,y1,x2,y2 in segs],
          "vias":[[int(round(x)),int(round(y))] if False else [x,y] for x,y in vias],"failed":False})
    if (i+1)%50==0: print(f"{i+1}/{len(items)} failed={len(failed)} t={time.time()-t0:.0f}s",flush=True)
print(f"DONE routed={len(items)-len(failed)} failed={len(failed)} t={time.time()-t0:.0f}s")
print("failed nets:",failed[:40])
json.dump(plan,open(r".work_conn_20261213/plan/plan_signal.json","w",encoding="utf-8"))
