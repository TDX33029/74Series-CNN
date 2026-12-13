"""v6: channel-confined routing.
- Grid 25 offset12.5 (v5 base).
- Forbidden cells: any cell whose center is within 46mil of ANY pad center that is NOT (start or target pad of current pair) -> handled via PADMAP precise centers.
  Precompute pad centers per net for the check; per-pair exemption: start/target pad (+ their neighbor pads of same net).
- Track occupancy: cell+orth (as v5, track-track proven 0 errs).
"""
import json,heapq,math
LIVE=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
STEP=25; NL=6; OFF=12.5
BX0,BX1,BY0,BY1=-100,12700,-4050,100
def gx(x): return int(round((x-OFF)/STEP))
def gy(y): return int(round((y-OFF)/STEP))
def cx(i): return OFF+i*STEP
def cy(j): return OFF+j*STEP
PADBYNET={}
ALLPADS=[]
for ds,info in LIVE.items():
    for p in info["pads"]:
        rec=(p["x"],p["y"],p.get("net") or "",ds,int(p["padNumber"]))
        ALLPADS.append(rec); PADBYNET.setdefault(rec[2],[]).append(rec)
# spatial index of pads by cell (300mil buckets)
BUCK=300
bucket={}
for rec in ALLPADS:
    bucket.setdefault((int(rec[0]//BUCK),int(rec[1]//BUCK)),[]).append(rec)
def pad_blocked(x,y,exempt_net,exempt_pts):
    # exempt_pts: set of (x,y) exact pad centers allowed near
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==exempt_net: continue
                if (rec[0],rec[1]) in exempt_pts: continue
                if math.hypot(x-rec[0],y-rec[1])<46: return True
    return False
occ=[set() for _ in range(NL)]
def occupy(i,j,lay):
    occ[lay].add((i,j))
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): occ[lay].add((i+dx,j+dy))
def astar(s,t,net,exempt_pts):
    (sx,sy),(tx,ty)=s,t
    if s==t: return [(sx,sy,0)],[]
    openh=[]; heapq.heappush(openh,(0,0,sx,sy,0))
    came={}; gscore={(sx,sy,0):0}; closed=set(); exp=0
    while openh:
        f,g,x,y,lay=heapq.heappop(openh)
        key=(x,y,lay)
        if key in closed: continue
        closed.add(key); exp+=1
        if exp>1500000: return None,[]
        if (x,y)==(tx,ty):
            path=[]; k=key
            while True:
                path.append((k[0],k[1],k[2]))
                if k not in came: break
                k=came[k]
            path.reverse()
            return path,[(a[0],a[1]) for a,b in zip(path,path[1:]) if a[2]!=b[2]]
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if not (gx(BX0)<=nx<=gx(BX1) and gy(BY0)<=ny<=gy(BY1)): continue
            ncx,ncy=cx(nx),cy(ny)
            if (nx,ny)!=(tx,ty):
                if (nx,ny) in occ[lay]: continue
                if pad_blocked(ncx,ncy,net,exempt_pts): continue
            k2=(nx,ny,lay); ng=g+1
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.2,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty):
                if (x,y) in occ[nl]: continue
                if pad_blocked(cx(x),cy(y),net,exempt_pts): continue
            k2=(x,y,nl); nv=g+3
            if gscore.get(k2,1e18)>nv:
                gscore[k2]=nv; came[k2]=key
                heapq.heappush(openh,(nv+(abs(tx-x)+abs(ty-y))*1.2,nv,x,y,nl))
    return None,[]
def compress(path):
    segs=[]; vias=[]
    if not path: return segs,vias
    runs=[]; cur=[path[0]]
    for p in path[1:]:
        if p[2]==cur[-1][2]: cur.append(p)
        else: runs.append(cur); cur=[p]
    runs.append(cur)
    for run in runs:
        pts=[(cx(i),cy(j)) for i,j,_ in run]
        simp=[pts[0]]
        for k in range(1,len(pts)-1):
            (x0,y0),(x1,y1),(x2,y2)=simp[-1],pts[k],pts[k+1]
            if (x0==x1==x2) or (y0==y1==y2): continue
            simp.append(pts[k])
        simp.append(pts[-1])
        lay=run[0][2]
        for a,b in zip(simp,simp[1:]):
            if a!=b: segs.append((lay,a[0],a[1],b[0],b[1]))
    for a,b in zip(path,path[1:]):
        if a[2]!=b[2]: vias.append((cx(a[0]),cy(a[1])))
    return segs,vias
def route_net(net,ends):
    cells=[(gx(e["x"]),gy(e["y"])) for e in ends]
    ce=sorted(zip(ends,cells),key=lambda t:t[0]["x"])
    allsegs=[]; allvias=set()
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        exempt={(ea["x"],ea["y"]),(eb["x"],eb["y"])}
        path,vc=astar(ca,cb,net,exempt)
        if path is None: return None,None
        segs,vias=compress(path)
        allsegs+=segs; allvias.update(vias)
        for (i,j,lay) in path: occupy(i,j,lay)
        for (vx,vy) in vias:
            for lay in range(NL): occ[lay].add((gx(vx),gy(vy)))
    return allsegs,sorted(allvias)
