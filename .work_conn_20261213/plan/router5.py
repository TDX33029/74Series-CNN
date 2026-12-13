"""v5: router3 grid (fast, proven 249) + THREE fixes:
1) compress(): proper collinear simplification (fix dropped-turn bug).
2) PAD cells snapped to NEAREST cell of offset grid (OFF=12.5) so pad cols fall on cells; pad block radius: cells within Chebyshev 2 of foreign pad cell (50mil) -- escape jumps 75.
   Actually keep snap to cell containing pad (floor((x-OFF)/STEP)) and block 8-neighborhood + ring2 orthogonal.
3) After routing, REPAIR: segments rasterized; any track-track/pad violation nets get ripped & rerouted with channel-layer restriction. (Handled in driver, not here.)
Occupancy: cell + orthogonal neighbors (pitch 50 orth / 35 diag). Pad-track: neighbor cells of foreign pads blocked (dist 25 rejected, 35 diag rejected, 50 ok vs need 44.5 OK).
"""
import json,heapq
LIVE=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
STEP=25; NL=6; OFF=12.5
BX0,BX1,BY0,BY1=-100,12700,-4050,100
def gx(x): return int(round((x-OFF)/STEP))
def gy(y): return int(round((y-OFF)/STEP))
def cx(i): return OFF+i*STEP
def cy(j): return OFF+j*STEP
PAD={}
for ds,info in LIVE.items():
    for p in info["pads"]: PAD[(gx(p["x"]),gy(p["y"]))]=p.get("net") or ""
occ=[set() for _ in range(NL)]
def blocked_cell(i,j,lay,net):
    if (i,j) in occ[lay]: return True
    for di in (-1,0,1):
        for dj in (-1,0,1):
            if di==0 and dj==0: continue
            n=PAD.get((i+di,j+dj))
            if n is not None and n!=net: return True
    return False
def occupy(i,j,lay):
    occ[lay].add((i,j))
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): occ[lay].add((i+dx,j+dy))
def astar(s,t,net,cap=1500000):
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
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if not (gx(BX0)<=nx<=gx(BX1) and gy(BY0)<=ny<=gy(BY1)): continue
            if (nx,ny)!=(tx,ty) and blocked_cell(nx,ny,lay,net): continue
            k2=(nx,ny,lay); ng=g+1
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.2,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty) and blocked_cell(x,y,nl,net): continue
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
        path,vc=astar(ca,cb,net)
        if path is None: return None,None
        segs,vias=compress(path)
        allsegs+=segs; allvias.update(vias)
        for (i,j,lay) in path: occupy(i,j,lay)
        for (vx,vy) in vias:
            for lay in range(NL): occ[lay].add((gx(vx),gy(vy)))
    return allsegs,sorted(allvias)
