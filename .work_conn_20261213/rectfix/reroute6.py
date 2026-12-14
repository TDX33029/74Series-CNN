import json, math, collections, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A

TARGETS = {'POOL1_MEM_NCE_OUT','POOL1_IN_ADDR11','POOL2_IN_ADDR11','POOL2_IN_ADDR8','POOL2_IN_ADDR0','DATA0'}
PIN1 = [(200,-230),(3500,-230),(6800,-230),(200,-510),(3500,-510),(6800,-510)]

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

def min_rect(lines, net):
    m=1e9; worst=None
    for ln in lines:
        for (cx,cy) in PIN1:
            v=seg_rect_edge(float(ln['X1']),float(ln['Y1']),float(ln['X2']),float(ln['Y2']),cx,cy,31.5,31.5)
            if v<m: m=v; worst=(cx,cy,ln)
    return m, worst

# --- live pads (incl new connectors) ---
s=open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_live_with_new64.json",encoding="utf-8",errors="replace").read()
i=s.find('{'); d,_=json.JSONDecoder().raw_decode(s[i:]); comps=d["result"]["components"]
pads=[]
for c in comps:
    for p in c.get("pads") or []:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w,h)/2.0, net=p.get("net") or "", isnew="_EXT" in (c.get("designator") or "")))
print("pads:",len(pads),flush=True)

# --- seed obstacles: old A copper + append copper EXCEPT the 6 target nets ---
old=json.load(open(r".work_conn_20261213/plan/subA_v41_plan.json",encoding="utf-8"))
app=json.load(open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan.json",encoding="utf-8"))
segs0=[]; vias0=[]
for e in old:
    if e.get("failed"): continue
    for ln in e["lines"]: segs0.append((float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),int(ln["Layer"])))
    for v in e["vias"]: vias0.append((float(v[0]),float(v[1])))
seed_old_n=len(segs0)
for e in app:
    if e["net"] in TARGETS: continue
    for ln in e["lines"]: segs0.append((float(ln["X1"]),float(ln["Y1"]),float(ln["X2"]),float(ln["Y2"]),int(ln["Layer"])))
    for v in e["vias"]: vias0.append((float(v[0]),float(v[1])))
print(f"seed: oldA={seed_old_n} + other80={len(segs0)-seed_old_n} total={len(segs0)} vias={len(vias0)}",flush=True)

M=A.Maps(pads, segs0, vias0)

# --- RECT-aware pad obstacles: circle infl(31.5+9) UNDERestimates RECT corners (half-diag 44.55) ---
# keep the circle marks (harmless, they're subsets) and ADD rectangle-inflated marks
# for the 6 pin1 RECT pads in pad_track, plus keep pad_via hole-rule circles.
import numpy as np
def mark_rect(mask, cx, cy, hw, hh, extra):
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

for (cx,cy) in PIN1:
    mark_rect(M.pad_track, cx, cy, 31.5, 31.5, A.infl(9.0))
    # pad_via: hole-rule is center distance 49.31 -> keep circle (already marked); add nothing needed
print("RECT obstacles added to pad_track",flush=True)

byn=collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)

# --- lane-probe sanity: is the corridor between pin1 and its neighbour still open on SOME layer? ---
def lane_probe():
    # probe disc at pin1 of B06 (-230 row) offset diagonally exits; just report blocked-cell count near each pin1
    for (cx,cy) in PIN1:
        line=[cx,cy]
        for dx,dy in [(125,-125),(-125,-125),(125,125),(-125,125),(0,125),(0,-125),(125,0),(-125,0)]:
            cells=0; openl=0
            for l in range(6):
                jc=int(round((cy+dy)/A.G)); ic=int(round((cx+dx)/A.G))
                c=(jc-A.KJ0)*A.NX+(ic-A.KI0)
                cells+=1
                if M.pad_track[jc-A.KJ0,ic-A.KI0]==False: pass
            line.append((dx,dy,bool(M.pad_track[int(round((cy+dy)/A.G))-A.KJ0, int(round((cx+dx)/A.G))-A.KI0])))
        print(" probe",line)
lane_probe()

out={}; stats={"ok":0,"fail":{},"rect_min":{}}; t0=time.time()
for net in sorted(TARGETS):
    ends=byn[net]
    start=next((q for q in ends if q["isnew"]), ends[0])
    connected={id(start)}; route_lines=[]; route_vias=[]; oknet=True; failwhy=None
    pending=[q for q in ends if id(q)!=id(start)]
    while pending:
        conns=[q for q in ends if id(q) in connected]
        tgt=min(pending, key=lambda q: min(math.hypot(q["x"]-c["x"],q["y"]-c["y"]) for c in conns))
        found=None
        for vc in (90.0,40.0,160.0,25.0,300.0):
            for src in conns:
                tb,vb=M.for_net(ends)
                r=A.astar(tb,vb,src,tgt,via_cost=vc,max_exp=6000000)
                if r is None: continue
                lines,vias=r
                m,_w=min_rect(lines,net)
                if m<6.0: continue
                L=sum(math.hypot(l["X2"]-l["X1"],l["Y2"]-l["Y1"]) for l in lines)
                if found is None or L<found[0]: found=(L,lines,vias,m)
            if found: break
        if not found:
            oknet=False; failwhy=f"no RECT-clean path to {tgt['ds']}.{tgt['pin']} remaining={len(pending)}"
            break
        _,lines,vias,m=found
        route_lines+=lines; route_vias+=[list(v) for v in vias]
        M.commit(lines,vias)
        connected.add(id(tgt)); pending.remove(tgt)
    if oknet:
        mm,_=min_rect(route_lines,net)
        out[net]={"net":net,"width":6,"lines":route_lines,"vias":route_vias,"failed":False}
        stats["ok"]+=1; stats["rect_min"][net]=round(mm,3)
        print(f"[{net}] OK segs={len(route_lines)} vias={len(route_vias)} rect_min={mm:.2f} ends={len(ends)} t={time.time()-t0:.0f}s",flush=True)
    else:
        stats["fail"][net]=failwhy
        print(f"[{net}] FAIL {failwhy} t={time.time()-t0:.0f}s",flush=True)
    json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect6_progress.json","w",encoding="utf-8"))

json.dump({"out":out,"stats":stats},open(r".work_conn_20261213/plan/bak_new64_20261214/rect6_result.json","w",encoding="utf-8"))
entries=[out[n] for n in sorted(out)]
json.dump(entries,open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan_rect6.json","w",encoding="utf-8"))
print("DONE ok:",stats["ok"],"/ 6  fail:",stats["fail"])
print("entries:",len(entries),"segs:",sum(len(e['lines']) for e in entries),"vias:",sum(len(e['vias']) for e in entries))
if stats["ok"]==6:
    # merged check: old A + other80 + new6 vs RECT pin1
    merged=[]
    for e in old:
        if not e.get("failed"): merged.append(e)
    for e in app:
        if e["net"] not in TARGETS: merged.append(e)
    merged+=entries
    bad=[]
    for e in merged:
        for ln in e["lines"]:
            mm,_=min_rect([ln],e["net"])
            if mm<6.0: bad.append((e["net"],round(mm,2)))
    print("MERGED(rect6) RECT violations:",len(bad),bad[:10])
    print("MERGED segs:",sum(len(e['lines']) for e in merged))
