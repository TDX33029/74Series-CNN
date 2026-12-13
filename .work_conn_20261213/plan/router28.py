import json,heapq,math
LIVE=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets_new.json",encoding="utf-8"))
STEP=25; NL=6; OFF=12.5
# real board rect: x 0..12598.4252 (320mm), y -3937.0079..0 (100mm).
# EDA Board Outline rule: track centerline must stay >=15mil from outline
# (9.5 measured on a segment whose endpoint grid snapped 19mil inside but
# arc/endpoint geometry reached 15.05). Use 25mil inset for safety.
BX0,BX1,BY0,BY1=37.5,12598.4252-37.5,-3937.0079+37.5,-37.5
def gx(x): return int(round((x-OFF)/STEP))
def gy(y): return int(round((y-OFF)/STEP))
def cx(i): return OFF+i*STEP
def cy(j): return OFF+j*STEP
GI0,GI1=gx(BX0),gx(BX1); GJ0,GJ1=gy(BY0),gy(BY1)
PADPTR=[]
for ds,info in LIVE.items():
    for p in info["pads"]:
        PADPTR.append((p["x"],p["y"],p.get("net") or ""))
BUCK=300
bucket={}
for rec in PADPTR: bucket.setdefault((int(rec[0]//BUCK),int(rec[1]//BUCK)),[]).append(rec)
def pad_clear(x,y,net,exempt):
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if (rec[0],rec[1]) in exempt: continue
                if math.hypot(x-rec[0],y-rec[1])<54: return False
    return True
def via_pad_clear(x,y,net,exempt,ownpads):
    # Via center must keep >=49.31mil from ALL own-net pad centers INCLUDING
    # edge endpoints (Hole-to-Hole 11.81 + via hole r6 + pad hole r31.5 = 49.31;
    # EDA fires even same-net AND even at endpoints -- measured: vias snapped
    # onto endpoint pads by the exempt in v24 gave 77 ownpad violations).
    # Other-net pads use 51 via annulus rule (10+31.5+6, +3.5 margin for the
    # TH-Pad-to-Track symbol-size discrepancy measured in v25 DRC: centerline
    # within 47.5 still violated because EDA pad symbol > 63mil).
    for (px,py) in ownpads:
        if math.hypot(x-px,y-py)<49.31: return False
    for bx in range(int((x-60)//BUCK),int((x+60)//BUCK)+1):
        for by in range(int((y-60)//BUCK),int((y+60)//BUCK)+1):
            for rec in bucket.get((bx,by),[]):
                if rec[2]==net: continue
                if (rec[0],rec[1]) in exempt: continue
                if math.hypot(x-rec[0],y-rec[1])<54: return False
    return True
occ=[set() for _ in range(NL)]
owner=[dict() for _ in range(NL)]  # (i,j)->net per layer
via_cells={}  # (i,j)->net
def cell_blocked(i,j,lay,net):
    if (i,j) in occ[lay]: return True
    for di in (-1,0,1):
        for dj in (-1,0,1):
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return True
    return False
def via_ok(i,j,net,lay_from=None):
    # Via (outer dia 20, r=10) legal only where NO other-net track centerline
    # passes within 19mil on ANY layer. On a 25mil grid, a diagonal run through
    # ANY Chebyshev-1 neighbor cell passes 17.7mil from the via center -> gap
    # 4.7 < 6 illegal (measured EDA Track-to-Via 4.68). So the whole 3x3 cell
    # neighborhood must be free of other-net track cells on every layer, and
    # free of other-net vias. Own-net cells (owner==net) are the via's own legs.
    for di in (-1,0,1):
        for dj in (-1,0,1):
            for lay in range(NL):
                o=owner[lay].get((i+di,j+dj))
                if o is not None and o!=net: return False
            if di==0 and dj==0: continue
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return False
    return True
def occupy(i,j,lay,net=None):
    occ[lay].add((i,j))
    if net is not None: owner[lay][(i,j)]=net
def via_near_cell(i,j,net):
    # True if any OTHER-net via lies within Chebyshev-1 of cell (i,j):
    # entering such a cell (even diagonally) brings the track centerline
    # within 17.7mil (diagonal step) or 25mil (orthogonal). Orthogonal 25mil
    # gives gap 12 >= 6 legal, BUT a via in the orthogonal neighbor cell also
    # blocks cell_blocked via 3x3 halo... halo allows own net only. For the
    # diagonal-squeeze case (17.7mil -> gap 4.7 illegal) we must forbid entering
    # ANY cell whose Chebyshev-1 neighborhood contains an other-net via when
    # the step is diagonal. We implement this in the diagonal-move guard using
    # this helper over the corner cells AND the destination cell.
    for di in (-1,0,1):
        for dj in (-1,0,1):
            vn=via_cells.get((i+di,j+dj))
            if vn is not None and vn!=net: return True
    return False
DIRS=[(1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
def astar(s,t,net,exempt,cap=4000000,ownpads=()):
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
            cost=1.414 if dx!=0 and dy!=0 else 1.0
            if dx!=0 and dy!=0:
                if cell_blocked(x+dx,y,lay,net) or cell_blocked(x,y+dy,lay,net): continue
                # Diagonal steps pass within 17.7mil of BOTH corner cells and of
                # 4 cells diagonally adjacent to the swept edge. If any other-net
                # via sits in those cells, track-to-via gap = 17.7-10-3 = 4.7 < 6
                # -> illegal. Forbid diagonal entry when the 2x2 block span or
                # its Chebyshev-1 halo contains another net's via.
                bad=False
                for (vi,vj) in ((x,y),(x+dx,y),(x,y+dy),(x+dx,y+dy)):
                    if via_near_cell(vi,vj,net): bad=True; break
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
                if not via_ok(x,y,net): continue
                if not pad_clear(cx(x),cy(y),net,exempt): continue
                if not via_pad_clear(cx(x),cy(y),net,exempt,ownpads): continue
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
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        exempt={(ea["x"],ea["y"]),(eb["x"],eb["y"])}
        path,vc=astar(ca,cb,net,exempt,ownpads=ownpads)
        if path is None: return None,None
        segs,vias=compress(path)
        allsegs+=segs; allvias.update(vias)
        for (i,j,lay) in path: occupy(i,j,lay,net)
        for (vx,vy) in vias:
            via_cells[(gx(vx),gy(vy))]=net
    return allsegs,sorted(allvias)
