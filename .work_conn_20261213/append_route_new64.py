import json, collections, math, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A

# 1) live pads (incl new connectors) from board list --include-pads
s=open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_live_with_new64.json",encoding="utf-8",errors="replace").read()
i=s.find('{'); d,_=json.JSONDecoder().raw_decode(s[i:])
comps=d["result"]["components"]
pads=[]
for c in comps:
    for p in c.get("pads") or []:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]), r=max(w,h)/2.0, net=p.get("net") or ""))
print("pads:",len(pads))
# 2) existing copper = subA plan (4260 segs) -> obstacles (same as board, verified)
plan=json.load(open(r".work_conn_20261213/plan/subA_v41_plan.json",encoding="utf-8"))
segs0=[]; vias0=[]
for e in plan:
    if e["failed"]: continue
    for ln in e["lines"]: segs0.append((float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),int(ln["Layer"])))
    for v in e["vias"]: vias0.append((float(v[0]),float(v[1])))
print("seed segs:",len(segs0),"vias:",len(vias0))
M=A.Maps(pads, segs0, vias0)
# 3) tasks: new-connector pads whose net has another pad on board
byn=collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
PWR={"GND","+5V","+VLED"}
tasks=[]
for p in pads:
    if "_EXT" not in (p["ds"] or ""): continue
    if p["net"] in PWR or not p["net"]: continue
    others=[q for q in byn[p["net"]] if q["ds"]!=p["ds"]]
    if others: tasks.append((p["net"], p, others))
print("tasks (paired signal endpoints):",len(tasks))
# sort: shortest first (span)
def span(t):
    n,p,os_=t
    return min(abs(p["x"]-o["x"])+abs(p["y"]-o["y"]) for o in os_)
tasks.sort(key=span)
out={}; stats={"ok":0,"fail":[]}
t0=time.time()
for idx,(net,p,others) in enumerate(tasks):
    done=False
    own=[q for q in byn[net]]
    for vc in (90.0, 40.0, 160.0):
        best=None
        for o in others:
            tb,vb=M.for_net(own)
            r=A.astar(tb,vb,p,o,via_cost=vc,max_exp=4000000)
            if r is not None:
                lines,vias=r
                L=sum(math.hypot(l["X2"]-l["X1"],l["Y2"]-l["Y1"]) for l in lines)
                if best is None or L<best[0]: best=(L,lines,vias,o)
        if best:
            _,lines,vias,o=best
            M.commit(lines,vias)
            out.setdefault(net,[]).append({"from":[p["ds"],p["pin"]],"to":[o["ds"],o["pin"]],"lines":lines,"vias":[list(v) for v in vias]})
            done=True; stats["ok"]+=1
            break
    if not done:
        stats["fail"].append((net,p["ds"],p["pin"]))
    if (idx+1)%20==0: print(f"[{idx+1}/{len(tasks)}] ok={stats['ok']} fail={len(stats['fail'])} t={time.time()-t0:.0f}s",flush=True)
    # periodic save
    if (idx+1)%40==0:
        json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/append_route_progress.json","w",encoding="utf-8"))
json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/append_route_result.json","w",encoding="utf-8"))
print("DONE ok:",stats["ok"],"fail:",len(stats["fail"]),stats["fail"][:20])
# emit plan file (incremental nets only): one entry per net with combined lines
entries=[]
for net,items in out.items():
    lines=[]; vias=[]
    for it in items:
        lines+=it["lines"]; vias+=it["vias"]
    entries.append({"net":net,"width":6,"lines":lines,"vias":vias,"failed":False})
json.dump(entries,open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan.json","w",encoding="utf-8"))
print("append entries:",len(entries),"segs:",sum(len(e['lines']) for e in entries),"vias:",sum(len(e['vias']) for e in entries))
