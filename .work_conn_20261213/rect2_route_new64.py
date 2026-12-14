import json, math, collections, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

def seg_rect_edge(x1,y1,x2,y2,cx,cy,hw,hh):
    def seg_pt(px,py,sx,sy,ex,ey):
        dx,dy=ex-sx,ey-sy; L2=dx*dx+dy*dy
        if L2==0: return math.hypot(px-sx,py-sy)
        t=max(0,min(1,((px-sx)*dx+(py-sy)*dy)/L2)); return math.hypot(px-(sx+t*dx),py-(sy+t*dy))
    for (x,y) in [(x1,y1),(x2,y2)]:
        if cx-hw<=x<=cx+hw and cy-hh<=y<=cy+hh: return -3.0
    edges=[(cx-hw,cy-hh,cx+hw,cy-hh),(cx+hw,cy-hh,cx+hw,cy+hh),(cx+hw,cy+hh,cx-hw,cy+hh),(cx-hw,cy+hh,cx-hw,cy-hh)]
    def seg_seg(a,b,c,d):
        return min(seg_pt(a[0],a[1],c[0],c[1],d[0],d[1]),seg_pt(b[0],b[1],c[0],c[1],d[0],d[1]),
                   seg_pt(c[0],c[1],a[0],a[1],b[0],b[1]),seg_pt(d[0],d[1],a[0],a[1],b[0],b[1]))
    return min(seg_seg((x1,y1),(x2,y2),(a,b),(c,d)) for a,b,c,d in edges)-3.0

def mark_rect(mask, cx, cy, hw, hh, extra):
    # cells whose center is within rect inflated by extra (Minkowski approx via clamped dist)
    R=extra
    i0,i1,j0,j1=A._cellbox(cx-hw-R,cy-hh-R,0)[0],A._cellbox(cx+hw+R,cy+hh+R,0)[1],A._cellbox(cx-hw-R,cy-hh-R,0)[2],A._cellbox(cx+hw+R,cy+hh+R,0)[3]
    i0=max(i0,A.KI0); i1=min(i1,A.KI1); j0=max(j0,A.KJ0); j1=min(j1,A.KJ1)
    if i1<i0 or j1<j0: return
    xs=(np.arange(i0,i1+1)*A.G)[None,:]; ys=(np.arange(j0,j1+1)*A.G)[:,None]
    dx=np.maximum(np.maximum((cx-hw)-xs,0),xs-(cx+hw))
    dy=np.maximum(np.maximum((cy-hh)-ys,0),ys-(cy+hh))
    d2=dx*dx+dy*dy
    sub=mask[j0-A.KJ0:j1-A.KJ0+1, i0-A.KI0:i1-A.KI0+1]
    np.logical_or(sub, d2 < R*R, out=sub)

s=open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_live_with_new64.json",encoding="utf-8",errors="replace").read()
i=s.find('{'); d,_=json.JSONDecoder().raw_decode(s[i:]); comps=d["result"]["components"]
pads=[]; newds=set()
for c in comps:
    isnew="_EXT" in (c.get("designator") or "")
    for p in c.get("pads") or []:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        shape=str(p.get("shape") or "")
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w,h)/2.0, net=p.get("net") or "", isnew=isnew, rect=("RECT" in shape)))
plan_old=json.load(open(r".work_conn_20261213/plan/subA_v41_plan.json",encoding="utf-8"))
segs0=[]; vias0=[]
for e in plan_old:
    if e["failed"]: continue
    for ln in e["lines"]: segs0.append((float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),int(ln["Layer"])))
    for v in e["vias"]: vias0.append((float(v[0]),float(v[1])))
# Maps with RECT-aware pad obstacles: build via Maps then override pad_track/pad_via for new pads
M=A.Maps(pads, segs0, vias0)
# rebuild pad_track: old pads circle infl(r+9); new RECT pads rect inflated by (9) euclid + seg inflation sqrt
# A.Maps already marked circles for all; add rect marks on top:
for p in pads:
    if p["rect"]:
        mark_rect(M.pad_track, p["x"], p["y"], 31.5, 31.5, A.infl(9.0))
        mark_rect(M.pad_via, p["x"], p["y"], 31.5, 31.5, 49.31)  # via center must be >=49.31 from pad CENTER (hole rule) - keep circle too
        A.mark_circle(M.pad_via, p["x"], p["y"], A.infl(49.31))
        mark_rect(M.via_pad_track_tmp if hasattr(M,'via_pad_track_tmp') else M.pad_track, p["x"], p["y"], 31.5, 31.5, A.infl(9.0))
print("RECT obstacles merged; seed segs:",len(segs0))
byn=collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
PWR={"GND","+5V","+VLED"}
newpads=[p for p in pads if p["isnew"]]
need=set()
for p in newpads:
    if p["net"] in PWR or not p["net"]: continue
    if any(q["ds"]!=p["ds"] for q in byn[p["net"]]): need.add(p["net"])
print("nets:",len(need))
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
out={}; stats={"ok":0,"fail":[]}; t0=time.time()
for idx,net in enumerate(order):
    ends=byn[net]
    start=next((q for q in ends if q["isnew"]), ends[0])
    connected={id(start)}; route_lines=[]; route_vias=[]; oknet=True
    pending=[q for q in ends if id(q)!=id(start)]
    while pending:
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
        if not found: oknet=False; break
        _,lines,vias=found
        route_lines+=lines; route_vias+=[list(v) for v in vias]
        M.commit(lines,vias)
        connected.add(id(tgt)); pending.remove(tgt)
    if oknet:
        out[net]={"net":net,"width":6,"lines":route_lines,"vias":route_vias,"failed":False}; stats["ok"]+=1
    else:
        stats["fail"].append(net)
    if (idx+1)%10==0:
        print(f"[{idx+1}/{len(order)}] ok={stats['ok']} fail={len(stats['fail'])} t={time.time()-t0:.0f}s",flush=True)
        json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect2_progress.json","w",encoding="utf-8"))
json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect2_result.json","w",encoding="utf-8"))
entries=list(out.values())
json.dump(entries,open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan_rect2.json","w",encoding="utf-8"))
print("DONE ok:",stats["ok"],"fail:",len(stats["fail"]),stats["fail"][:20])
print("entries:",len(entries),"segs:",sum(len(e['lines']) for e in entries),"vias:",sum(len(e['vias']) for e in entries))
# old copper vs new RECT (pre-existing)
badold=[]
for e in plan_old:
    if e["failed"]: continue
    for ln in e["lines"]:
        for p in newpads:
            if p["net"]==e["net"]: continue
            if seg_rect_edge(float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),p["x"],p["y"],31.5,31.5)<6.0:
                badold.append((e["net"],p["ds"],p["pin"]))
print("old vs newRECT violations:",len(badold),badold[:10])
