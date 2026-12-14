import json, math, collections, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A

def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def seg_rect_edge(x1,y1,x2,y2,cx,cy,hw,hh):
    def seg_seg(a,b,c,d):
        return min(seg_pt(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt(c[0],c[1],d[0],d[1],b[0],b[1]),
                   seg_pt(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt(a[0],a[1],b[0],b[1],d[0],d[1]))
    for (x,y) in [(x1,y1),(x2,y2)]:
        if cx-hw<=x<=cx+hw and cy-hh<=y<=cy+hh: return -3.0
    edges=[(cx-hw,cy-hh,cx+hw,cy-hh),(cx+hw,cy-hh,cx+hw,cy+hh),(cx+hw,cy+hh,cx-hw,cy+hh),(cx-hw,cy+hh,cx-hw,cy-hh)]
    return min(seg_seg((x1,y1),(x2,y2),(a,b),(c,d)) for a,b,c,d in edges)-3.0

# live pads
s=open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_live_with_new64.json",encoding="utf-8",errors="replace").read()
i=s.find('{'); d,_=json.JSONDecoder().raw_decode(s[i:]); comps=d["result"]["components"]
pads=[]
for c in comps:
    for p in c.get("pads") or []:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]), r=max(w,h)/2.0, net=p.get("net") or ""))
newpads=[p for p in pads if "_EXT" in (p["ds"] or "")]
print("pads:",len(pads),"new:",len(newpads))
# seed copper: ONLY old A plan (4260) as obstacles; append plan will be rebuilt fully with RECT guard
plan_old=json.load(open(r".work_conn_20261213/plan/subA_v41_plan.json",encoding="utf-8"))
app_old=json.load(open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan.json",encoding="utf-8"))
segs0=[]; vias0=[]
for e in plan_old:
    if e["failed"]: continue
    for ln in e["lines"]: segs0.append((float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),int(ln["Layer"])))
    for v in e["vias"]: vias0.append((float(v[0]),float(v[1])))
M=A.Maps(pads, segs0, vias0)
# NOTE: Maps uses circle infl for ALL pads incl RECT new ones (r=31.5 -> infl(40.5)).
# RECT half-diagonal=44.55; circle 31.5 underestimates corners. Fix: after each commit we
# verify candidate lines against RECT exactly; reject+retry with via_cost variants / other target.
# Also seed old-copper vs new RECT pads must be checked (old copper was routed before new pads existed).
byn=collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
PWR={"GND","+5V","+VLED"}
# which nets need routing: nets touching a new connector with another endpoint
need=set()
for p in newpads:
    if p["net"] in PWR or not p["net"]: continue
    if any(q["ds"]!=p["ds"] for q in byn[p["net"]]): need.add(p["net"])
print("nets to (re)route:",len(need))
# order: spans descending (long first, like A)
def span(net):
    ps=byn[net]; xs=[q["x"] for q in ps]; ys=[q["y"] for q in ps]
    return (max(xs)-min(xs))+(max(ys)-min(ys))
order=sorted(need, key=lambda n:-span(n))
def rect_ok(lines, net):
    for ln in lines:
        for p in newpads:
            if p["net"]==net: continue
            if seg_rect_edge(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],p["x"],p["y"],31.5,31.5)<6.0: return False
    return True
def rect_ok_vs_old(lines, net):
    # also vs old pads circle is already in Maps; new RECT is the new constraint. Old segs vs new RECT checked separately.
    return rect_ok(lines, net)
out={}; stats={"ok":0,"fail":[]}
t0=time.time()
for idx,net in enumerate(order):
    ends=byn[net]
    # connect: new-connector endpoints first to nearest other endpoint; then any remaining endpoints Prim-style
    connected=set()
    # start from first endpoint (prefer new-connector pad)
    start=next((q for q in ends if "_EXT" in (q["ds"] or "")), ends[0])
    connected.add(id(start)); route_lines=[]; route_vias=[]
    oknet=True
    pending=[q for q in ends if id(q)!=id(start)]
    while pending:
        # nearest pending to connected set (grid dist approx euclid)
        conns=[q for q in ends if id(q) in connected]
        tgt=min(pending, key=lambda q: min(math.hypot(q["x"]-c["x"],q["y"]-c["y"]) for c in conns))
        found=None
        for vc in (90.0,40.0,160.0,25.0):
            for src in conns:
                tb,vb=M.for_net(ends)
                r=A.astar(tb,vb,src,tgt,via_cost=vc,max_exp=4000000)
                if r is None: continue
                lines,vias=r
                if not rect_ok(lines,net): continue
                L=sum(math.hypot(l["X2"]-l["X1"],l["Y2"]-l["Y1"]) for l in lines)
                if found is None or L<found[0]: found=(L,lines,vias)
            if found: break
        if not found:
            oknet=False; break
        _,lines,vias=found
        route_lines+=lines; route_vias+=[list(v) for v in vias]
        M.commit(lines,vias)
        connected.add(id(tgt)); pending.remove(tgt)
    if oknet:
        out[net]={"net":net,"width":6,"lines":route_lines,"vias":route_vias,"failed":False}
        stats["ok"]+=1
    else:
        stats["fail"].append(net)
        # NOTE: partial commits stay in Maps (conservative obstacles) - acceptable
    if (idx+1)%15==0:
        print(f"[{idx+1}/{len(order)}] ok={stats['ok']} fail={len(stats['fail'])} t={time.time()-t0:.0f}s",flush=True)
        json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect_route_progress.json","w",encoding="utf-8"))
json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect_route_result.json","w",encoding="utf-8"))
entries=list(out.values())
json.dump(entries,open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan_rect.json","w",encoding="utf-8"))
print("DONE ok:",stats["ok"],"fail:",len(stats["fail"]),stats["fail"][:20])
print("entries:",len(entries),"segs:",sum(len(e['lines']) for e in entries),"vias:",sum(len(e['vias']) for e in entries))
# old copper vs new RECT pads (pre-existing risk, report only)
badold=0
for e in plan_old:
    if e["failed"]: continue
    for ln in e["lines"]:
        for p in newpads:
            if p["net"]==e["net"]: continue
            if seg_rect_edge(float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),p["x"],p["y"],31.5,31.5)<6.0: badold+=1
print("old-copper vs new RECT violations:",badold)
