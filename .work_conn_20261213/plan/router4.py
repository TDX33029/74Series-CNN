"""v4: continuous-coordinate Manhattan routing (no grid quantization of endpoints).
- Endpoints exact pad coords. Escape: stub from pad along outward x (away from connector center col) 150mil, then A* on 25mil grid (offset 12.5 grid).
- Occupancy: segment-based rasterization with TRUE clearance inflation: rasterize each track segment into grid cells it passes within (halfwidth+clearance) -> blocked cells for other nets.
  Track half 3 (sig) /5 (pow); clearances: track-track 10 -> inflate 13/15 from centerline; pad (r31.5)-track: 31.5+3+10=44.5.
- Pads: blocked disc radius 45mil (cells whose center within 45 of pad center, excl own-net pads).
- Vias: disc radius 12+5+10=27 (via outer 24/2=12) + track half... via-track: 12+3+10=25.
Grid cell 25mil, origin offset so pad cols (x=...61.1) fall between cells: use cell centers at 12.5+25k; pad at 12061.1 -> nearest cell 12062.5 dist 1.4 fine.
"""
import json,heapq,math
LIVE=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
STEP=25; NL=6; OFF=12.5
BX0,BX1,BY0,BY1=-50,12650,-3900,50
def gx(x): return int(round((x-OFF)/STEP))
def gy(y): return int(round((y-OFF)/STEP))
def cx(i): return OFF+i*STEP
def cy(j): return OFF+j*STEP
PAD={}
for ds,info in LIVE.items():
    for p in info["pads"]: PAD.setdefault((gx(p["x"]),gy(p["y"])),set()).add(p.get("net") or "")
occ=[set() for _ in range(NL)]  # blocked cells (inflated)
def disc_cells(x,y,r):
    i0,i1=gx(x-r),gx(x+r); j0,j1=gy(y-r),gy(y+r)
    for i in range(i0,i1+1):
        for j in range(j0,j1+1):
            if math.hypot(cx(i)-x,cy(j)-y)<=r: yield (i,j)
def seg_cells(x1,y1,x2,y2,r):
    # cells within distance r of segment
    if x1==x2:
        j0,j1=gy(min(y1,y2)-r),gy(max(y1,y2)+r); i0,i1=gx(x1-r),gx(x1+r)
        for i in range(i0,i1+1):
            if abs(cx(i)-x1)>r: continue
            for j in range(j0,j1+1):
                if min(y1,y2)-r<=cy(j)<=max(y1,y2)+r: yield (i,j)
    elif y1==y2:
        i0,i1=gx(min(x1,x2)-r),gx(max(x1,x2)+r); j0,j1=gy(y1-r),gy(y1+r)
        for j in range(j0,j1+1):
            if abs(cy(j)-y1)>r: continue
            for i in range(i0,i1+1):
                if min(x1,x2)-r<=cx(i)<=max(x1,x2)+r: yield (i,j)
    else: raise ValueError("diag")
ownpad_cache={}
def blocked_cell(i,j,lay,net):
    if (i,j) in occ[lay]: return True
    # foreign pad within 45: check pads in neighboring cells +/-2
    for di in (-2,-1,0,1,2):
        for dj in (-2,-1,0,1,2):
            s=PAD.get((i+di,j+dj))
            if s and not (len(s)==1 and net in s):
                # precise: pad centers stored? approximate by cell center dist<=45+35
                for n in s:
                    if n!=net: return True
    return False
def occupy_seg(x1,y1,x2,y2,lay,width):
    r=width/2+10
    for c in seg_cells(x1,y1,x2,y2,r): occ[lay].add(c)
def occupy_via(x,y):
    for lay in range(NL):
        for c in disc_cells(x,y,27): occ[lay].add(c)
def astar(s,t,net):
    (sx,sy),(tx,ty)=s,t
    if s==t: return [(sx,sy,0)],[]
    openh=[]; heapq.heappush(openh,(0,0,sx,sy,0))
    came={}; gscore={(sx,sy,0):0}; closed=set(); exp=0
    while openh:
        f,g,x,y,lay=heapq.heappop(openh)
        key=(x,y,lay)
        if key in closed: continue
        closed.add(key); exp+=1
        if exp>900000: return None,[]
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
            if (nx,ny)!=(tx,ty) and blocked_cell(nx,ny,lay,net): continue
            k2=(nx,ny,lay); ng=g+1
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.15,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty) and blocked_cell(x,y,nl,net): continue
            k2=(x,y,nl); nv=g+4
            if gscore.get(k2,1e18)>nv:
                gscore[k2]=nv; came[k2]=key
                heapq.heappush(openh,(nv+(abs(tx-x)+abs(ty-y))*1.15,nv,x,y,nl))
    return None,[]
def cells_to_segs(path,width):
    # path cells (i,j,lay) -> segments in mil between cell centers, collinear simplified. Endpoints handled by caller (stubs).
    segs=[]; vias=[]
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
def route_pair(net,ea,eb,width):
    # stubs: from each pad outward along x: direction = away from pad column center of its connector (use +x for east col pad, -x for west col? simpler: stub toward channel: sign = +1 if pad is west col else -1... use connector center: stub away from connector center x)
    def stub(e):
        c=LIVE[e["conn"]]["center"]
        sgn=1 if e["x"]<c["x"]-60 else (-1 if e["x"]>c["x"]+60 else 1)
        # pads at ctrx+/-50: west col x<ctr -> stub east(+1) into connector?? No: escape should go outward from connector body: west col -> -x, east col -> +x. But pins cols are ctrx-52.5/ctrx+47.6. Use: west col (-x), east col (+x).
        sgn = -1 if e["x"]<c["x"] else 1
        return (e["x"],e["y"]),(e["x"]+sgn*150,e["y"])
    (ax,ay),(asx,asy)=stub(ea); (bx,by),(bsx,bsy)=stub(eb)
    # layer for stub tracks: try L1? stubs on layer0 of grid plan (L1). Occupy check via seg_cells directly.
    # Start A* from stub end cell to stub end cell, layer free (start layer 0)
    s=(gx(asx),gy(asy)); t=(gx(bsx),gy(bsy))
    path,vias_cells=astar(s,t,net)
    if path is None: return None,None
    segs,vias=cells_to_segs(path,width)
    # prepend/append stubs (layer = first/last run layer respectively)
    lay0=segs[0][0] if segs else 0; lay1=segs[-1][0] if segs else 0
    segs=[(lay0,ax,ay,asx,asy)]+segs+[(lay1,bsx,bsy,bx,by)]
    # vias at stub junctions stay as-is (grid vias); ensure via list includes layer changes (cells_to_segs already)
    return segs,vias
def route_net(net,ends,width=6):
    es=sorted(ends,key=lambda e:e["x"])
    allsegs=[]; allvias=set()
    for ea,eb in zip(es,es[1:]):
        r=route_pair(net,ea,eb,width)
        if r[0] is None: return None,None
        segs,vias=r
        allsegs+=segs; allvias.update(vias)
        for lay,x1,y1,x2,y2 in segs: occupy_seg(x1,y1,x2,y2,lay,width)
        for vx,vy in vias: occupy_via(vx,vy)
    return allsegs,sorted(allvias)
