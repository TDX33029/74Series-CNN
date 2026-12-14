import json,sys,time,collections,math
sys.path.insert(0,r".work_conn_20261213/plan")
import r95_router3 as R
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
def sigfailed():
    return sum(1 for n,e in plan.items() if e.get("failed") and n not in ("GND","+5V","+VLED"))
def unoccupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occ[lay].pop((R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1))),None)
    for vx,vy in e["vias"]:
        R.via_cells.pop((R.gx(vx),R.gy(vy)),None)
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occ[lay][(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)))]=e["net"]
    for vx,vy in e["vias"]:
        R.via_cells[(R.gx(vx),R.gy(vy))]=e["net"]
def install(net,segs,vias):
    e={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    plan[net]=e; return e
def blockers(net,k=12):
    ends=R.NETS.get(net) or []
    if not ends: return []
    xs=[e["x"] for e in ends]; x0,x1=min(xs),max(xs); ys=[e["y"] for e in ends]; y0,y1=min(ys),max(ys)
    scored=[]
    for n,e in plan.items():
        if e["failed"] or n==net or n in ("GND","+5V","+VLED"): continue
        hit=0
        for ln in e["lines"]:
            if max(ln["X1"],ln["X2"])>=x0-150 and min(ln["X1"],ln["X2"])<=x1+150 and max(ln["Y1"],ln["Y2"])>=y0-150 and min(ln["Y1"],ln["Y2"])<=y1+150:
                hit+=1
        if hit: scored.append((-hit,n))
    scored.sort(); return [n for _,n in scored[:k]]
t0=time.time()
for i,(span,net) in enumerate(items):
    segs,vias=R.route_net(net,R.NETS[net],cap=3000000)
    if segs is None: plan[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
    else: install(net,segs,vias)
    if (i+1)%25==0: print(f"{i+1}/{len(items)} sigfailed={sigfailed()} t={time.time()-t0:.0f}s",flush=True)
print("round0 sigfailed:",sigfailed(),f"t={time.time()-t0:.0f}s",flush=True)
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_r95c_round0.json","w",encoding="utf-8"))
for rnd in range(5):
    failed=[n for n,e in plan.items() if e.get("failed") and n not in ("GND","+5V","+VLED")]
    if not failed: break
    print(f"--- rip round {rnd}: {len(failed)} failed t={time.time()-t0:.0f}s",flush=True)
    netnew=0
    for net in failed:
        segs,vias=R.route_net(net,R.NETS[net],cap=8000000)
        if segs is not None:
            install(net,segs,vias); netnew+=1; continue
        bl=blockers(net,12)
        saved={b:plan.get(b) for b in bl}
        for b in bl:
            if b in plan and not plan[b]["failed"]:
                unoccupy_entry(plan[b]); plan[b]={"net":b,"width":6,"lines":[],"vias":[],"failed":True}
        segs,vias=R.route_net(net,R.NETS[net],cap=8000000)
        if segs is not None:
            install(net,segs,vias); netnew+=1
            for b in bl:
                s2,v2=R.route_net(b,R.NETS[b],cap=3000000) if b in R.NETS else (None,None)
                if s2 is not None: install(b,s2,v2)
        else:
            for b in bl:
                if saved.get(b) and not saved[b]["failed"]:
                    plan[b]=saved[b]; occupy_entry(saved[b])
    print(f"round {rnd} done netnew={netnew} sigfailed={sigfailed()} t={time.time()-t0:.0f}s",flush=True)
    json.dump(list(plan.values()),open(rf".work_conn_20261213/plan/plan_r95c_r{rnd}.json","w",encoding="utf-8"))
    if netnew==0: break
    if sigfailed()<=15: break
json.dump(list(plan.values()),open(r".work_conn_20261213/plan/plan_r95c_raw.json","w",encoding="utf-8"))
sig=[e for e in plan.values() if e["net"] not in ("GND","+5V","+VLED")]
print("TOTAL routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
print("layers:",dict(sorted(collections.Counter(ln['Layer'] for e in sig if not e['failed'] for ln in e['lines']).items())))
print("horiz:",sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['Y1']==ln['Y2']),"vert:",sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['X1']==ln['X2']))
