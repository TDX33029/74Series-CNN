import sys, math, json, collections
sys.path.insert(0,"tools/route_b01/work")
from geoutil import Board

b=Board("tools/route_b01/work/B01_baseline_20261122.json")
NETS={
 "$1N2388":[("LED_READY_I","2"),("R1037","2")],
 "DONE":[("U1009","17"),("R1010","2"),("J20001","19")],
 "ERROR":[("U1009","15"),("R1012","2"),("J20001","20")],
 "RESULT_VALID":[("U1009","16"),("R1014","2"),("J20001","46")],
 "START":[("U1011","2"),("R1006","2"),("J20001","47")],
 "/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N":[("U1013","1"),("U1014","11"),("R1040","2")],
 "/B01_S01_SUPERVISOR/TC11":[("U1020","11"),("U1025","9")],
 "/B01_S01_SUPERVISOR/TC4":[("U1019","14"),("U1024","12")],
 "/B01_S01_SUPERVISOR/TC_CARRY3":[("U1021","15"),("U1022","10")],
}
padmap={}
for c in b.d["components"]:
    for p in c.get("pads",[]):
        padmap[(c["designator"],p["padNumber"])]=p

def flood(net, layer, start, step=10, limit=60000):
    reach=set(); frontier=[(start[0],start[1])]
    n=0
    while frontier and n<limit:
        x,y=frontier.pop(); k=(round(x),round(y))
        if k in reach: continue
        reach.add(k); n+=1
        for dx,dy in [(step,0),(-step,0),(0,step),(0,-step),(step,step),(step,-step),(-step,step),(-step,-step)]:
            nx,ny=x+dx,y+dy
            if (round(nx),round(ny)) in reach: continue
            if b.seg_clearance(net,layer,x,y,nx,ny)[0]: frontier.append((nx,ny))
    return reach

for net,pads in NETS.items():
    print("="*80); print("NET",net)
    for ref,pn in pads:
        p=padmap[(ref,pn)]; layers=[1,2] if p["layer"]==12 else [p["layer"]]
        for L in layers:
            r=flood(net,L,(p["x"],p["y"]))
            if not r: continue
            xs=[q[0] for q in r]; ys=[q[1] for q in r]
            # other pads reachable?
            hits=[]
            for ref2,pn2 in pads:
                if (ref2,pn2)==(ref,pn): continue
                p2=padmap[(ref2,pn2)]
                if any(abs(q[0]-p2["x"])<=12 and abs(q[1]-p2["y"])<=12 for q in r): hits.append(ref2+"."+pn2)
            # via sites (standard 20/12)
            vias=sum(1 for q in r if b.via_clearance(net,q[0],q[1],diameter=20,hole=12)[0])
            print("  %-14s %-3s L%-3s reach=%-6d bbox=(%5.0f,%6.0f)-(%5.0f,%6.0f) via20=%-4d hits=%s"%(
                ref,pn,L,len(r),min(xs),min(ys),max(xs),max(ys),vias,",".join(hits)))
