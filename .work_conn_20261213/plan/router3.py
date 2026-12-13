"""v3 router: FIXES vs router2:
- occupancy radius: orthogonal neighbors ONLY (no diagonals) -> tracks can sit diagonally-adjacent (25*sqrt2=35.4 pitch)
- pad clearance: check true geometry: pad circle r=31.5 (63/2), track half 3 (sig) /5 (pow), clearance 10 => center dist >= 44.5/46.5.
  Grid 25: cells at dist<=25 rejected, dist 35.4 rejected?? 35.4<44.5 -> diagonal cell adjacent to pad also rejected. Use: reject pad neighbors in 8-neighborhood BUT endpoints exempt handled by 'allow target/source cells'.
  For escape: first step from pad must go diagonal/orthogonal 50 (2 cells) - handled since pad cell itself is start (exempt), next cell at dist 25 from pad rejected -> effectively escape jumps 50. OK.
- track-track: no diagonal occupy => two tracks 25 apart orthogonal share edge cells? occupy cell+orth neighbors => min center pitch 50 orthogonal, 35 diagonal. Clearance = pitch-6: 44 / 29. Safe.
- via on pad cell allowed (own-net pad exempt via PAD net match: blocked() checks net!=own -> own pads pass).
"""
import json,heapq,sys
LIVE=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
STEP=25; NL=6
BX0,BX1,BY0,BY1=-100,12700,-4050,100
def gx(x): return int(round(x/STEP))
def gy(y): return int(round(y/STEP))
PAD={}
for ds,info in LIVE.items():
    for p in info["pads"]: PAD[(gx(p["x"]),gy(p["y"]))]=p.get("net") or ""
occ=[set() for _ in range(NL)]
def blocked(ix,iy,lay,net):
    if (ix,iy) in occ[lay]: return True
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            if dx==0 and dy==0: continue
            n=PAD.get((ix+dx,iy+dy))
            if n is not None and n!=net: return True
    return False
def occupy(ix,iy,lay):
    occ[lay].add((ix,iy))
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): occ[lay].add((ix+dx,iy+dy))
def astar(s,t,net,cap=1200000):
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
            if (nx,ny)!=(tx,ty) and blocked(nx,ny,lay,net): continue
            k2=(nx,ny,lay); ng=g+1
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                heapq.heappush(openh,(ng+(abs(tx-nx)+abs(ty-ny))*1.2,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty) and blocked(x,y,nl,net): continue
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
        pts=[(c[0]*STEP,c[1]*STEP) for c in run]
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
        if a[2]!=b[2]: vias.append((a[0]*STEP,a[1]*STEP))
    return segs,vias
def route_net(net,ends):
    cells=[(gx(e["x"]),gy(e["y"])) for e in ends]
    ce=sorted(zip(ends,cells),key=lambda t:t[0]["x"])
    allsegs=[]; allvias=set()
    for (ea,ca),(eb,cb) in zip(ce,ce[1:]):
        path,vias=astar(ca,cb,net)
        if path is None: return None,None
        segs,vs=compress(path)
        allsegs+=segs; allvias.update(vs)
        for (ix,iy,lay) in path: occupy(ix,iy,lay)
        for (vx,vy) in vs:
            for lay in range(NL): occ[lay].add((gx(vx),gy(vy)))
    return allsegs,sorted(allvias)
