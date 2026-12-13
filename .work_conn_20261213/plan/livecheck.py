"""True-clearance checker over a plan (used by repair loops). Returns bad-net set + counts."""
import json,math,collections
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
PADS=[]
for ds,info in live.items():
    for p in info["pads"]:
        w=p.get("width") or 63; h=p.get("height") or 63
        if min(w,h)<5: w=h=max(w,h)
        PADS.append((ds,p.get("net") or "",p["x"],p["y"],max(w,h)/2))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def seg_seg(a,b,c,d): return min(seg_pt(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt(c[0],c[1],d[0],d[1],b[0],b[1]),seg_pt(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt(a[0],a[1],b[0],b[1],d[0],d[1]))
def pad_layers(ds): return range(6) if ds.startswith("J") else (1,)
_bucket={}
for r in PADS: _bucket.setdefault((int(r[2]//250),int(r[3]//250)),[]).append(r)
def nearby_pads(x,y):
    out=[]
    for bx in range(int((x-120)//250),int((x+120)//250)+1):
        for by in range(int((y-120)//250),int((y+120)//250)+1):
            out+=_bucket.get((bx,by),[])
    return out
def check_net(entry,others_by_layer):
    """others_by_layer: dict lay -> list of (net,width,x1,y1,x2,y2). Returns list of violation strings."""
    errs=[]; net=entry["net"]; w=entry["width"]; half=w/2
    own=[ln for ln in entry["lines"]]
    for ln in own:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        mx,my=(x1+x2)/2,(y1+y2)/2
        for rec in nearby_pads(mx,my):
            if rec[1]==net: continue
            if lay not in pad_layers(rec[0]): continue
            d=seg_pt(x1,y1,x2,y2,rec[2],rec[3])-rec[4]-half
            if d<10.0: errs.append(f"pad {d:.1f}v{rec[0]}")
        # midpoint sampling for long segs vs other tracks (endpoint method misses crossing middles? seg_seg handles)
        for n2,w2,a,b,c,d2 in others_by_layer.get(lay,[]):
            if n2==net: continue
            if max(x1,x2)<min(a,c)-50 or max(a,c)<min(x1,x2)-50 or max(y1,y2)<min(b,d2)-50 or max(b,d2)<min(y1,y2)-50: continue
            dist=seg_seg((x1,y1),(x2,y2),(a,b),(c,d2))-(w+w2)/2
            if dist<10.0: errs.append(f"trk {dist:.1f}v{n2}")
    for vx,vy in entry["vias"]:
        for rec in nearby_pads(vx,vy):
            if rec[1]==net: continue
            if math.hypot(vx-rec[2],vy-rec[3])-rec[4]-12<10: errs.append("via-pad")
        for lay in range(6):
            for n2,w2,a,b,c,d2 in others_by_layer.get(lay,[]):
                if n2==net: continue
                if seg_pt(a,b,c,d2,vx,vy)-w2/2-12<10: errs.append("via-trk")
    return errs
def index_others(plan,exclude_net):
    idx=collections.defaultdict(list)
    for e in plan:
        if e["failed"] or e["net"]==exclude_net: continue
        for ln in e["lines"]: idx[ln["Layer"]].append((e["net"],e["width"],ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]))
    return idx
