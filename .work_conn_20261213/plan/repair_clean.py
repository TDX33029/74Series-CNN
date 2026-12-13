import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router5 as R, livecheck as LC
plan=json.load(open(r".work_conn_20261213/plan/plan_v5.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
bad=json.load(open(r".work_conn_20261213/plan/badnets_v5.json",encoding="utf-8"))["bad"]
print("bad nets to repair:",len(bad),flush=True)
# rebuild occupancy from GOOD nets only
R.occ=[set() for _ in range(R.NL)]
def occupy_entry(e):
    # rasterize entry segments onto grid cells (cell centers within 13mil of segment centerline => mark cell+orth)
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1))//R.STEP)+1
        for i in range(n+1):
            ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
            R.occupy(ix,iy,lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
for e in plan:
    if not e["failed"] and e["net"] not in bad: occupy_entry(e)
print("occupancy rebuilt from good nets",flush=True)
def route_with_check(net,ends):
    """Try routing; if result violates true clearance vs current board, rip & fail."""
    # snapshot occ sizes to rollback
    snap=[set(s) for s in R.occ]
    segs,vias=R.route_net(net,ends)
    if segs is None: return None,None
    entry={"net":net,"width":10 if net in ("GND","+5V","+VLED") else 6,
           "lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],
           "vias":[[x,y] for x,y in vias],"failed":False}
    others=LC.index_others(list(by.values()),net)
    errs=LC.check_net(entry,others)
    if errs:
        R.occ=snap
        return None,errs[:3]
    return (segs,vias),None
still=[]
for i,net in enumerate(bad):
    ends=None
    if net in R.NETS: ends=R.NETS[net]
    else:
        # power nets: rebuild per-conn ends (all pads of net + caps) - big; use stored plan_v5 lines as fallback skip -> mark still
        still.append(net); print(f"[{i+1}/{len(bad)}] {net} SKIP(power, manual)",flush=True); continue
    r,errs=route_with_check(net,ends)
    # routing already occupied via route_net side effects; on success keep, on fail rollback done
    if r is None:
        # restore old entry occupancy? old was bad; leave failed (no copper) - will mark failed
        by[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
        still.append(net); print(f"[{i+1}/{len(bad)}] {net} STILL-BAD {errs}",flush=True)
    else:
        segs,vias=r
        by[net]={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
        print(f"[{i+1}/{len(bad)}] {net} FIXED segs={len(segs)}",flush=True)
print("repaired ok:",len(bad)-len(still),"still bad/failed:",len(still))
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_v5r.json","w",encoding="utf-8"))
json.dump({"still":still},open(r".work_conn_20261213/plan/repair_still.json","w",encoding="utf-8"),ensure_ascii=False)
