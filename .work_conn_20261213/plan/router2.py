"""v2: 25mil grid, layer-change cost 3, heuristic 1.2, no orthogonal inflate (cell = track slot).
Pad clearance: radius 2 cells (50mil) around foreign pads. Track spacing via 25 grid + occupy radius1 diag.
"""
import json,heapq,collections,sys,time
LIVE=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
NETS=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
STEP=25
BX0,BX1,BY0,BY1=-100,12700,-4050,100
def gx(x): return int(round(x/STEP))
def gy(y): return int(round(y/STEP))
NL=6
PAD={}
for ds,info in LIVE.items():
    for p in info["pads"]:
        PAD[(gx(p["x"]),gy(p["y"]))]=p.get("net") or ""
occ=[set() for _ in range(NL)]
def blocked(ix,iy,lay,net):
    if (ix,iy) in occ[lay]: return True
    # foreign pad within 1 cell (25mil): pad half 31.5 + track half 3 + clear 10 = 44.5 -> need 2 cells? use radius1 (cells at dist<=1): center dist 25 <44 reject; dist 50 ok. So check dist<=1 in L_inf? use euclid<=1.5
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            n=PAD.get((ix+dx,iy+dy))
            if n is not None and n!=net: return True
    return False
def occupy(ix,iy,lay):
    occ[lay].add((ix,iy))
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
        occ[lay].add((ix+dx,iy+dy))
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
            vias=[(a[0],a[1]) for a,b in zip(path,path[1:]) if a[2]!=b[2]]
            return path,vias
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if not (gx(BX0)<=nx<=gx(BX1) and gy(BY0)<=ny<=gy(BY1)): continue
            if (nx,ny)!=(tx,ty) and blocked(nx,ny,lay,net): continue
            k2=(nx,ny,lay); ng=g+1
            if gscore.get(k2,1e18)>ng:
                gscore[k2]=ng; came[k2]=key
                h=abs(tx-nx)+abs(ty-ny)
                heapq.heappush(openh,(ng+h*1.25,ng,nx,ny,lay))
        for nl in range(NL):
            if nl==lay: continue
            if (x,y)!=(tx,ty) and blocked(x,y,nl,net): continue
            k2=(x,y,nl); nv=g+3
            if gscore.get(k2,1e18)>nv:
                gscore[k2]=nv; came[k2]=key
                h=abs(tx-x)+abs(ty-y)
                heapq.heappush(openh,(nv+h*1.25,nv,x,y,nl))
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
if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="one":
        net=sys.argv[2]
        t0=time.time(); segs,vias=route_net(net,NETS[net]); print(net,"seg",None if segs is None else len(segs),"t",round(time.time()-t0,1))
    elif mode=="all":
        order_mode=sys.argv[2] if len(sys.argv)>2 else "long"
        items=[]
        for net,ends in NETS.items():
            if len(ends)<2: continue
            xs=[e["x"] for e in ends]; span=max(xs)-min(xs)
            items.append((span,net))
        items.sort(reverse=(order_mode=="long"))
        plan=[]; failed=[]; t0=time.time()
        for i,(span,net) in enumerate(items):
            segs,vias=route_net(net,NETS[net])
            if segs is None:
                plan.append({"net":net,"width":6,"lines":[],"vias":[],"failed":True}); failed.append(net)
            else:
                plan.append({"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False})
            if (i+1)%50==0: print(f"{i+1}/{len(items)} failed={len(failed)} t={time.time()-t0:.0f}s",flush=True)
        print(f"DONE routed={len(items)-len(failed)} failed={len(failed)} t={time.time()-t0:.0f}s")
        print("failed:",failed[:30])
        json.dump(plan,open(r".work_conn_20261213/plan/plan_signal_v2.json","w",encoding="utf-8"))
