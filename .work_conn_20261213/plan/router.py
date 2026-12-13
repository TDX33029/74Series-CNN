"""Offline manual-router for backplane: grid A* with via cost, 6 layers.
Produces plan JSON compatible with `easyeda pcb plan-apply` (array of {net,width,lines,vias,failed}).
Layers: plan idx 0..5 -> L1,L2,L15,L16,L17,L18 (all signal per user; power via tracks too).
Grid step 50mil; pad escape + channel tracks. Width 6mil everywhere (power 10).
Rules targeted: track-track 10mil(min clear 0.254mm=10mil), pad-track ~10mil; model inflate: track 16,pitch 50.
"""
import json,heapq,collections,sys
LIVE=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
POWER={"GND","+5V","+VLED"}
BX0,BX1,BY0,BY1=-200,12800,-4150,200
STEP=50
OX,OY=0,0
def gx(x): return int(round((x-OX)/STEP))
def gy(y): return int(round((y-OY)/STEP))
NX=gx(BX1)-gx(BX0)+1; NY=gy(BY1)-gy(BY0)+1
print(f"grid {NX}x{NY}={NX*NY} cells/layer x6")
# pad map: (gx,gy) -> net ; inflated obstacles per net computed on fly via pad grid + clearance radius
PAD={}
for ds,info in LIVE.items():
    for p in info["pads"]:
        net=p.get("net") or ""
        PAD[(gx(p["x"]),gy(p["y"]))]=net
# obstacles: dict (ix,iy,layer) blocked for tracks of other nets. Precompute pad discs radius 1 cell (50mil) -> covers 63mil pad + clearance.
def disc(cx,cy,r):
    for dx in range(-r,r+1):
        for dy in range(-r,r+1):
            if dx*dx+dy*dy<=r*r+0.5: yield (cx+dx,cy+dy)
NL=6
# occ[layer] set of cells occupied by tracks/vias (with radius1 inflate for spacing)
occ=[set() for _ in range(NL)]
paddisc={}  # (ix,iy)->net
for (ix,iy),net in PAD.items():
    paddisc[(ix,iy)]=net
def blocked(ix,iy,lay,net):
    if (ix,iy) in occ[lay]: return True
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            n=paddisc.get((ix+dx,iy+dy))
            if n is not None and n!=net: return True
    return False
def occupy(ix,iy,lay):
    occ[lay].add((ix,iy))
    # inflate 1 orthogonally for track-track spacing at 50 grid (approx)
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        occ[lay].add((ix+dx,iy+dy))
def astar(s,t,net):
    (sx,sy),(tx,ty)=s,t
    if s==t: return [s],[]  # same cell: no move
    openh=[]; heapq.heappush(openh,(0,0,sx,sy,0))
    came={}; gscore={(sx,sy,0):0}; closed=set()
    expanded=0
    while openh:
        f,g,x,y,lay=heapq.heappop(openh)
        key=(x,y,lay)
        if key in closed: continue
        closed.add(key); expanded+=1
        if expanded>400000: return None,[]
        if (x,y)==(tx,ty):
            # reconstruct cells with layers
            path=[]; k=key
            while k in came or k==(sx,sy,0):
                path.append((k[0],k[1],k[2]))
                if k not in came: break
                k=came[k]
            path.reverse()
            vias=[]
            for a,b in zip(path,path[1:]):
                if a[2]!=b[2]: vias.append((a[0],a[1]))
            return path,vias
        ng=g+1
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if not (gx(BX0)<=nx<=gx(BX1) and gy(BY0)<=ny<=gy(BY1)): continue
            if blocked(nx,ny,lay,net) and (nx,ny)!=(tx,ty): continue
            k2=(nx,ny,lay)
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                h=abs(tx-nx)+abs(ty-ny)
                heapq.heappush(openh,(ng+h*1.4,ng,nx,ny,lay))
        # via change layer (cost 8)
        for nl in range(NL):
            if nl==lay: continue
            if blocked(x,y,nl,net) and (x,y)!=(tx,ty): continue
            k2=(x,y,nl); nv=g+8
            if gscore.get(k2,1e18)>nv:
                gscore[k2]=nv; came[k2]=key
                h=abs(tx-x)+abs(ty-y)
                heapq.heappush(openh,(nv+h*1.4,nv,x,y,nl))
    return None,[]
def compress(path):
    """path: list of (ix,iy,lay) -> segments [(lay,x1,y1,x2,y2)] in mil, manhattan L/Z simplified"""
    segs=[]
    if not path: return segs,[]
    # split by layer runs
    runs=[]
    cur=[path[0]]
    for p in path[1:]:
        if p[2]==cur[-1][2]: cur.append(p)
        else: runs.append(cur); cur=[p]
    runs.append(cur)
    vias=[]
    for run in runs:
        pts=[(OX+c[0]*STEP,OY+c[1]*STEP) for c in run]
        # simplify collinear
        simp=[pts[0]]
        for i in range(1,len(pts)-1):
            (x0,y0),(x1,y1),(x2,y2)=simp[-1],pts[i],pts[i+1]
            if (x0==x1==x2) or (y0==y1==y2): continue
            simp.append(pts[i])
        simp.append(pts[-1])
        lay=run[0][2]
        for a,b in zip(simp,simp[1:]):
            if a!=b: segs.append((lay,a[0],a[1],b[0],b[1]))
    for a,b in zip(path,path[1:]):
        if a[2]!=b[2]: vias.append((OX+a[0]*STEP,OY+a[1]*STEP))
    return segs,vias
def route_net(net,ends,width=6):
    cells=[(gx(e["x"]),gy(e["y"])) for e in ends]
    # order: sort by x for MST chain
    ce=sorted(zip(ends,cells),key=lambda t:t[0]["x"])
    allsegs=[]; allvias=set()
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        path,vias=astar(ca,cb,net)
        if path is None: return None,None
        segs,vs=compress(path)
        allsegs+=segs; allvias.update(vs)
        for (ix,iy,lay) in path: occupy(ix,iy,lay)
        for (vx,vy) in vs:
            vx_i,vy_i=gx(vx),gy(vy)
            for lay in range(NL): occ[lay].add((vx_i,vy_i))
    return allsegs,sorted(allvias)
if __name__=="__main__":
    mode=sys.argv[1] if len(sys.argv)>1 else "test"
    if mode=="test":
        # route shortest 20 nets only, report
        items=sorted([(len(ends),n) for n,ends in NETS.items() if len(ends)>=2])
        ok=fail=0
        for _,net in items[:40]:
            ends=NETS[net]
            segs,vias=route_net(net,ends)
            if segs is None: fail+=1; print("FAIL",net)
            else: ok+=1
        print(f"test40: ok={ok} fail={fail}")
