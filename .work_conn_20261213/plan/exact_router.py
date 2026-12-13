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
# pads: fix ellipse slivers (shape[1] in mm for some) -> circle 63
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
def pad_clear(x,y,net,exempt):
    # track centerline to other pad center >= 31.5+3+6=40.5 ring + margin -> 44.5
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if (rec[0],rec[1]) in exempt: continue
                if math.hypot(x-rec[0],y-rec[1])<44.5: return False
    return True
def via_own_clear(x,y,net,ends):
    # via center to ANY own-net pad center >= 49.31 (no exempt)
    for (px,py) in ends:
        if math.hypot(x-px,y-py)<49.31: return False
    return True
def via_other_clear(x,y,net):
    # via center to other pad center >= 10+31.5+6 = 47.5
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if math.hypot(x-rec[0],y-rec[1])<47.5: return False
    return True
# occupancy: per-layer cell -> net; via cell -> net
occ=[{} for _ in range(NL)]
via_cells={}
def cell_blocked(i,j,lay,net):
    o=occ[lay].get((i,j))
    if o is not None and o!=net: return True
    return False
def via_near(i,j,net):
    # any other-net via within Chebyshev-1 (blocks diagonal squeezes)
    for di in (-1,0,1):
        for dj in (-1,0,1):
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return True
    return False
def via_ok(i,j,net,ownpads):
    # via pierces all layers: clean 3x3 neighborhood of other-net tracks + vias
    for di in (-1,0,1):
        for dj in (-1,0,1):
            for lay in range(NL):
                o=occ[lay].get((i+di,j+dj))
                if o is not None and o!=net: return False
            if di==0 and dj==0: continue
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return False
    x,y=cx(i),cy(j)
    if not via_own_clear(x,y,net,ownpads): return False
    if not via_other_clear(x,y,net): return False
    return True
DIRS=[(1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
def astar(s,t,net,exempt,ownpads,cap=8000000):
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
            cost=1.41421356 if dx!=0 and dy!=0 else 1.0
            if dx!=0 and dy!=0:
                # diagonal: both orthogonal neighbors must be free (no corner squeeze),
                # and no other-net via in the 2x2 block span
                if cell_blocked(x+dx,y,lay,net) or cell_blocked(x,y+dy,lay,net): continue
                bad=False
                for (vi,vj) in ((x,y),(x+dx,y),(x,y+dy),(x+dx,y+dy)):
                    for di in (-1,0,1):
                        for dj in (-1,0,1):
                            vn=via_cells.get((vi+di,vj+dj))
                            if vn is not None and vn!=net: bad=True; break
                        if bad: break
                    if bad: break
                if bad: continue
            if (nx,ny)!=(tx,ty):
                if cell_blocked(nx,ny,lay,net): continue
                if not pad_clear(cx(nx),cy(ny),net,exempt): continue
            k2=(nx,ny,lay); ng=g+cost
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.0,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty):
                if not via_ok(x,y,net,ownpads): continue
                if not pad_clear(cx(x),cy(y),net,exempt): continue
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
def route_net(net,ends):
    ownpads=[(e["x"],e["y"]) for e in ends]
    cells=[(gx(e["x"]),gy(e["y"])) for e in ends]
    ce=sorted(zip(ends,cells),key=lambda t:t[0]["x"])
    allsegs=[]; allvias=set()
    staged=[]
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        exempt={(ea["x"],ea["y"]),(eb["x"],eb["y"])}
        path,vc=astar(ca,cb,net,exempt,ownpads)
        if path is None: return None,None
        staged.append((path,ca,cb))
    for path,ca,cb in staged:
        segs,vias=compress(path)
        allsegs+=segs; allvias.update(vias)
        for (i,j,lay) in path: occ[lay][(i,j)]=net
        for (vx,vy) in vias:
            via_cells[(gx(vx),gy(vy))]=net
    return allsegs,sorted(allvias)
