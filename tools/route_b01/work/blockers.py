import sys, json, math
sys.path.insert(0,"tools/route_b01/work")
from geoutil import Board

base=json.load(open("tools/route_b01/work/B01_cur6.json"))

def flood_vias(net,sx,sy,L):
    b=Board("tools/route_b01/work/B01_cur6.json")
    b.tracks={k:[t for t in v] for k,v in b.tracks.items()}
    b.vias=[v for v in b.vias]
    b.pads={k:[p for p in v] for k,v in b.pads.items()}
    step=10; reach=set(); fr=[(sx,sy)]; n=0
    while fr and n<8000:
        x,y=fr.pop(); k=(round(x),round(y))
        if k in reach: continue
        reach.add(k); n+=1
        for dx,dy in [(step,0),(-step,0),(0,step),(0,-step),(step,step),(step,-step),(-step,step),(-step,-step)]:
            nx,ny=x+dx,y+dy
            if (round(nx),round(ny)) in reach: continue
            if b.seg_clearance(net,L,x,y,nx,ny)[0]: fr.append((nx,ny))
    sites=[q for q in reach if b.via_clearance(net,q[0],q[1])[0]]
    return len(reach), sites

cases=[("DONE",3092,-1586.5,2),("$1N2388",3177,-1961.5,2)]

for net,sx,sy,L in cases:
    print("="*60); print("NET",net)
    n0,s0=flood_vias(net,sx,sy,L)
    print("baseline reach",n0,"via sites",len(s0))
    # gather candidate blocker nets from objects near the pocket
    blockers=set()
    for t in base["copper"]["lines"]:
        if t["layer"]==L and t.get("net")!=net and math.hypot(t["startX"]-sx,t["startY"]-sy)<300:
            blockers.add(t.get("net"))
    for v in base["copper"]["vias"]:
        if v.get("net")!=net and math.hypot(v["x"]-sx,v["y"]-sy)<300:
            blockers.add(v.get("net"))
    for bn in sorted(str(x) for x in blockers):
        # build modified dump in memory, write temp file
        mod=dict(base)
        mc=dict(base["copper"])
        mc["lines"]=[t for t in base["copper"]["lines"] if t.get("net")!=bn]
        mc["vias"]=[v for v in base["copper"]["vias"] if v.get("net")!=bn]
        mod["copper"]=mc
        fn="tools/route_b01/work/tmp_rm_%s.json"%abs(hash(bn))
        json.dump(mod,open(fn,"w"))
        import geoutil
        geoutil.Board.__init__.__globals__  # noqa
        b=Board(fn)
        step=10; reach=set(); fr=[(sx,sy)]; n=0
        while fr and n<8000:
            x,y=fr.pop(); k=(round(x),round(y))
            if k in reach: continue
            reach.add(k); n+=1
            for dx,dy in [(step,0),(-step,0),(0,step),(0,-step),(step,step),(step,-step),(-step,step),(-step,-step)]:
                nx,ny=x+dx,y+dy
                if (round(nx),round(ny)) in reach: continue
                if b.seg_clearance(net,L,x,y,nx,ny)[0]: fr.append((nx,ny))
        sites=[q for q in reach if b.via_clearance(net,q[0],q[1])[0]]
        if sites: print("  RIP",bn,"-> reach",n,"via sites",len(sites),"eg",sites[:3])
