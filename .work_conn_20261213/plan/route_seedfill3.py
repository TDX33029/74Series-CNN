import json,sys,time,collections,math
sys.path.insert(0,r".work_conn_20261213/plan")
import fine_router2 as R
seed=json.load(open(r".work_conn_20261213/plan/plan_exact4_c.json",encoding="utf-8"))
by={e["net"]:e for e in seed}
# occupy seed routed nets (sampled cells every 6.25mil to be safe)
def occupy_entry(e):
    net=e["net"]
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//6.25)+1
        for i in range(n+1):
            R.occ[lay][(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)))]=net
    for vx,vy in e["vias"]:
        R.via_cells[(R.gx(vx),R.gy(vy))]=net
seed_routed=[]
for e in seed:
    if e["failed"] or e["net"] in ("GND","+5V","+VLED"): continue
    occupy_entry(e); seed_routed.append(e["net"])
print("seed occupied:",len(seed_routed),flush=True)
failed0=sorted(e["net"] for e in seed if e["failed"] and e["net"] not in ("GND","+5V","+VLED") and e["net"] in R.NETS and len(R.NETS[e["net"]])>=2)
print("to fill:",len(failed0),flush=True)
t0=time.time(); still=[]
for i,net in enumerate(failed0):
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None:
        still.append(net); print(f"[{i+1}/{len(failed0)}] STILL {net} t={time.time()-t0:.0f}s",flush=True); continue
    by[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    print(f"[{i+1}/{len(failed0)}] filled {net} segs={len(segs)} vias={len(vias)} t={time.time()-t0:.0f}s",flush=True)
for net in still:
    by[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_seedfill3_raw.json","w",encoding="utf-8"))
sig=[e for e in by.values() if e["net"] not in ("GND","+5V","+VLED")]
print("TOTAL routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
print("layers:",dict(sorted(collections.Counter(ln['Layer'] for e in sig if not e['failed'] for ln in e['lines']).items())))
print("horiz:",sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['Y1']==ln['Y2']),"vert:",sum(1 for e in sig if not e['failed'] for ln in e['lines'] if ln['X1']==ln['X2']))
print("STILL:",len(still),still)
