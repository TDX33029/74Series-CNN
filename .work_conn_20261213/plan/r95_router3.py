import json,heapq,math,collections
LIVE=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets_new.json",encoding="utf-8"))
STEP=25; NL=6; OFF=12.5
BX0,BX1,BY0,BY1=37.5,12598.4252-37.5,-3937.0079+37.5,-37.5
def gx(x): return int(round((x-OFF)/STEP))
def gy(y): return int(round((y-OFF)/STEP))
def cx(i): return OFF+i*STEP
def cy(j): return OFF+j*STEP
GI0,GI1=gx(BX0),gx(BX1); GJ0,GJ1=gy(BY0),gy(BY1)
PADPTR=[]
padbynet=collections.defaultdict(list)
for ds,info in LIVE.items():
    for p in info["pads"]:
        net=p.get("net") or ""
        PADPTR.append((p["x"],p["y"],net))
        padbynet[net].append((p["x"],p["y"]))
BUCK=300
bucket={}
for rec in PADPTR: bucket.setdefault((int(rec[0]//BUCK),int(rec[1]//BUCK)),[]).append(rec)
def pad_clear(x,y,net,exempt,rad):
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if (rec[0],rec[1]) in exempt: continue
                if math.hypot(x-rec[0],y-rec[1])<rad: return False
    return True
def own_clear(x,y,net_ends):
    for (px,py) in net_ends:
        if math.hypot(x-px,y-py)<49.31: return False
    return True
def other_clear(x,y,net):
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if math.hypot(x-rec[0],y-rec[1])<47.5: return False
    return True
occ=[{} for _ in range(NL)]
via_cells={}
def via_near(i,j,net):
    for di in (-1,0,1):
        for dj in (-1,0,1):
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return True
    return False
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def step_via_ok(x1,y1,x2,y2,net):
    # EXACT guard: the step centerline segment must stay >=19mil from every
    # other-net via center (10 outer radius + 3 half-width + 6 clearance).
    # An orthogonal step through a cell orthogonally adjacent to a via passes
    # at 25mil -> legal, two 6mil tracks fit in the seam gap. A diagonal step
    # squeezing past a via cell passes at 17.7mil -> illegal, rejected here
    # by true segment distance (old code blanket-banned the whole 3x3).
    for di in (-1,0,1):
        for dj in (-1,0,1):
            pass
    # candidate vias: cells within Chebyshev-2 of the segment bbox
    i0,i1=sorted((gx(min(x1,x2)),gx(max(x1,x2))))
    j0,j1=sorted((gy(min(y1,y2)),gy(max(y1,y2))))
    for i in range(i0-2,i1+3):
        for j in range(j0-2,j1+3):
            vn=via_cells.get((i,j))
            if vn is not None and vn!=net:
                if seg_pt(x1,y1,x2,y2,cx(i),cy(j))<20.0: return False
    return True
def cell_blocked(i,j,lay,net):
    o=occ[lay].get((i,j))
    if o is not None and o!=net: return True
    # via-cell itself on any layer is blocked for other nets (dist 0);
    # neighbor cells are judged by exact step distance in astar, not here.
    vn=via_cells.get((i,j))
    if vn is not None and vn!=net: return True
    return False
def via_ok(i,j,net,ownpads):
    # NEW via: no other-net track centerline within 19mil on ANY layer.
    # Grid check: other-net track cells in 3x3 could still pass at 17.7
    # (diagonal run) -> forbid any other-net track cell in 3x3 whose own
    # segment could come within 19; conservatively keep 3x3 for vias only
    # (vias are sparse; tracks may use orthogonal neighbor lanes freely).
    for di in (-1,0,1):
        for dj in (-1,0,1):
            for lay in range(NL):
                o=occ[lay].get((i+di,j+dj))
                if o is not None and o!=net: return False
            if di==0 and dj==0: continue
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return False
    x,y=cx(i),cy(j)
    if not own_clear(x,y,ownpads): return False
    if not other_clear(x,y,net): return False
    return True
DIRS=[(1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
def astar(s,t,net,exempt,ownpads,cap=3000000):
    (sx,sy),(tx,ty)=s,t
    if s==t: return [(sx,sy,0)],[]
    openh=[]; heapq.heappush(openh,(0,0,sx,sy,0))
    came={}; gscore={(sx,sy,0):0}; closed=set(); exp=0
    while openh:
        f,g,x,y,lay=heapq.heappop(openh)
        key=(x,y,lay)
        if key in closed: continue
        closed.add(key); exp+=1
        if exp>cap: return None,[]
        if (x,y)==(tx,ty):
            path=[]; k=key
            while True:
                path.append((k[0],k[1],k[2]))
                if k not in came: break
                k=came[k]
            path.reverse()
            return path,[(a[0],a[1]) for a,b in zip(path,path[1:]) if a[2]!=b[2]]
        for dx,dy in DIRS:
            nx,ny=x+dx,y+dy
            if not (GI0<=nx<=GI1 and GJ0<=ny<=GJ1): continue
            # H-preference (user seam observation): penalize vertical runs so
            # escape stays horizontal along the seam gap (two 6mil tracks fit
            # between vias) instead of trunking top-to-bottom across seams.
            # Vertical step x1.6, diagonal x1.2 relative to horizontal x1.0.
            if dx!=0 and dy!=0: cost=1.41421356*1.2
            elif dy!=0: cost=1.6
            else: cost=1.0
            if dx!=0 and dy!=0:
                if cell_blocked(x+dx,y,lay,net) or cell_blocked(x,y+dy,lay,net): continue
            # exact via-distance guard for EVERY step (orthogonal neighbor
            # lanes at 25mil pass; diagonal squeezes at 17.7mil are rejected)
            if not step_via_ok(cx(x),cy(y),cx(nx),cy(ny),net): continue
            if (nx,ny)!=(tx,ty):
                if cell_blocked(nx,ny,lay,net): continue
                if not pad_clear(cx(nx),cy(ny),net,exempt,44.5): continue
            k2=(nx,ny,lay); ng=g+cost
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.0,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty):
                if not via_ok(x,y,net,ownpads): continue
                if not pad_clear(cx(x),cy(y),net,exempt,44.5): continue
            k2=(x,y,nl); nv=g+3
            if gscore.get(k2,1e18)>nv:
                gscore[k2]=nv; came[k2]=key
                heapq.heappush(openh,(nv+(abs(tx-x)+abs(ty-y))*1.0,nv,x,y,nl))
    return None,[]
def compress(path):
    segs=[]; vias=[]
    for a,b in zip(path,path[1:]):
        if a[2]!=b[2]: vias.append((cx(a[0]),cy(a[1])))
    runs=[]; cur=[path[0]]
    for p_ in path[1:]:
        if p_[2]==cur[-1][2]: cur.append(p_)
        else: runs.append(cur); cur=[p_]
    runs.append(cur)
    for run in runs:
        pts=[(cx(i),cy(j)) for i,j,_ in run]
        lay=run[0][2]
        steps=[]
        for a,b in zip(pts,pts[1:]):
            steps.append(((b[0]>a[0])-(b[0]<a[0]),(b[1]>a[1])-(b[1]<a[1])))
        legs=[]
        for st in steps:
            if legs and legs[-1][0]==st: legs[-1][1]+=1
            else: legs.append([st,1,False])
        out=[pts[0]]; pos=pts[0]
        for li in range(len(legs)):
            d,n,consumed=legs[li]
            if consumed: continue
            end=(pos[0]+d[0]*STEP*n, pos[1]+d[1]*STEP*n)
            if li < len(legs)-1:
                d2=legs[li+1][0]
                dot=d[0]*d2[0]+d[1]*d2[1]
                if dot==0 and n>=1 and legs[li+1][1]>=1:
                    corner=end
                    short=(corner[0]-d[0]*STEP, corner[1]-d[1]*STEP)
                    nxt=(corner[0]+d2[0]*STEP, corner[1]+d2[1]*STEP)
                    out.append(short); out.append(nxt)
                    legs[li+1][1]-=1
                    pos=nxt
                    continue
            out.append(end); pos=end
        for a,b in zip(out,out[1:]):
            if a!=b: segs.append((lay,a[0],a[1],b[0],b[1]))
    return segs,vias
def route_net(net,ends,cap=3000000):
    ownpads=[(e["x"],e["y"]) for e in ends]
    cells=[(gx(e["x"]),gy(e["y"])) for e in ends]
    ce=sorted(zip(ends,cells),key=lambda t:t[0]["x"])
    allsegs=[]; allvias=set()
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        exempt={(ea["x"],ea["y"]),(eb["x"],eb["y"])}
        path,vc=astar(ca,cb,net,exempt,ownpads,cap=cap)
        if path is None: return None,None
        segs,vias=compress(path)
        allsegs+=segs; allvias.update(vias)
        for (i,j,lay) in path: occ[lay][(i,j)]=net
        for (vx,vy) in vias:
            via_cells[(gx(vx),gy(vy))]=net
    return allsegs,sorted(allvias)
