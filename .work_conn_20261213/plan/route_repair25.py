import json,sys,time,math
sys.path.insert(0,r".work_conn_20261213/plan")
import router25 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v24.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
sieve=json.load(open(r".work_conn_20261213/plan/sieve_v24_bad.json",encoding="utf-8"))
BAD=sieve["badnets"]
badset=set(BAD)
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay,e["net"])
    for vx,vy in e["vias"]:
        R.via_cells[(R.gx(vx),R.gy(vy))]=e["net"]
for e in plan:
    if e["failed"] or e["net"] in badset: continue
    occupy_entry(e)
print("base occupied, rerouting",len(BAD),flush=True)
still=[]
for net in BAD:
    ends=R.NETS.get(net)
    if not ends: still.append(net); print("no ends",net,flush=True); continue
    segs,vias=R.route_net(net,ends)
    if segs is None:
        still.append(net); print("STILL FAIL",net,flush=True); continue
    by[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    print("repaired",net,"segs",len(segs),"vias",len(vias),flush=True)
for net in still:
    by[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_repair25_raw.json","w",encoding="utf-8"))
print("STILL:",len(still),still,flush=True)
print("routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",sum(1 for e in by.values() if e["failed"]),flush=True)
