import json,sys,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router2 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_signal_v2.json",encoding="utf-8"))
# rebuild occupancy from successful nets
R.occ=[set() for _ in range(R.NL)]
oknets={}
for e in plan:
    if e["failed"]: continue
    oknets[e["net"]]=e
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]
        lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
            R.occupy(ix,iy,lay)
    for vx,vy in e["vias"]:
        for lay in range(R.NL): R.occ[lay].add((R.gx(vx),R.gy(vy)))
def rip(net):
    e=oknets.pop(net,None)
    if not e: return
    for ln in e["lines"]:
        x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
        n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
        for i in range(n+1):
            ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
            R.occ[lay].discard((ix,iy))
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                R.occ[lay].discard((ix+dx,iy+dy))
    plan2=[x for x in plan if x["net"]!=net]
    return plan2
def install(net,segs,vias):
    e={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    oknets[net]=e
    return e
def seg_blockers(net):
    """occupancy cells near straight-line corridor -> approximate blocker nets (skip: return first nearby nets)"""
    ends=R.NETS[net]
    xs=[e["x"] for e in ends]; ys=[e["y"] for e in ends]
    x0,x1=min(xs),max(xs); y0=min(ys)
    cand=[]
    for n,e in oknets.items():
        for ln in e["lines"]:
            if max(ln["X1"],ln["X2"])>=x0 and min(ln["X1"],ln["X2"])<=x1 and abs(ln["Y1"]-y0)<600:
                cand.append(n); break
    return cand[:8]
failed=[e["net"] for e in plan if e["failed"]]
print("round1 retry failed:",len(failed))
still=[]
for net in failed:
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None:
        install(net,segs,vias); print("direct-ok",net); continue
    # rip up to 8 blockers, retry, restore if still fail
    bl=seg_blockers(net)
    saved={}
    for b in bl:
        saved[b]=oknets.get(b)
        if b in oknets:
            tmp=rip(b)
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is not None:
        install(net,segs,vias); print("rip-ok",net,"ripped",bl)
        # re-route ripped nets
        for b in bl:
            s2,v2=R.route_net(b,R.NETS[b])
            if s2 is not None: install(b,s2,v2)
            else:
                print("  ripped net lost:",b); still.append(b)
    else:
        # restore
        for b in bl:
            if saved[b]: oknets[b]=saved[b]
            # re-occupy
            e=saved[b]
            if e:
                for ln in e["lines"]:
                    x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]; lay=ln["Layer"]
                    n=max(abs(x2-x1),abs(y2-y1))//R.STEP+1
                    for i in range(n+1):
                        ix=R.gx(x1+(x2-x1)*i/max(n,1)); iy=R.gy(y1+(y2-y1)*i/max(n,1))
                        R.occupy(ix,iy,lay)
        still.append(net); print("still-fail",net,"blockers tried",bl)
print("still failed:",len(still),still[:20])
out=list(oknets.values())+[{"net":n,"width":6,"lines":[],"vias":[],"failed":True} for n in still]
json.dump(out,open(r".work_conn_20261213/plan/plan_signal_v3.json","w",encoding="utf-8"))
print("saved plan_signal_v3.json routed:",len(oknets),"failed:",len(still))
