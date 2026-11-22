import sys, json, math, collections, subprocess
sys.path.insert(0,"tools/route_b01/work")
import geoutil
geoutil.CLEAR=6.2
from geoutil import Board

DUMP=sys.argv[1]
DRY = "--apply" not in sys.argv
b=Board(DUMP)
my_nets={"$1N2388","DONE","ERROR","RESULT_VALID","START",
 "/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N","/B01_S01_SUPERVISOR/TC11",
 "/B01_S01_SUPERVISOR/TC4","/B01_S01_SUPERVISOR/TC_CARRY3"}

def std(dx,dy,tol=0.5):
    return abs(dx)<tol or abs(dy)<tol or abs(abs(dx)-abs(dy))<tol

def candidates(x1,y1,x2,y2):
    dx=x2-x1; dy=y2-y1
    sx=1 if dx>0 else -1; sy=1 if dy>0 else -1
    m=min(abs(dx),abs(dy))
    out=[]
    if m>1:
        # 45 first then axis
        out.append(((x1+sx*m,y1+sy*m),(x2,y2)))
        # axis first then 45
        out.append(((x2,y1),(x2,y2)) if False else ((x1,y1+dy),(x2,y2)))
    # axis+axis (L)
    out.append(((x2,y1),(x2,y2)))
    out.append(((x1,y2),(x2,y2)))
    return out

fixable=[]; unfixable=[]
for t in b.d["copper"]["lines"]:
    if t.get("net") not in my_nets: continue
    x1,y1,x2,y2=t["startX"],t["startY"],t["endX"],t["endY"]
    if std(x2-x1,y2-y1): continue
    L=t["layer"]; net=t["net"]; wid=t["lineWidth"]
    best=None
    for (mx,my),(nx,ny) in candidates(x1,y1,x2,y2):
        if not std(mx-x1,my-y1) or not std(nx-mx,ny-my): continue
        a=b.seg_clearance(net,L,x1,y1,mx,my,wid)
        c=b.seg_clearance(net,L,mx,my,nx,ny,wid)
        if a[0] and c[0]:
            score=min(a[1],c[1])
            if best is None or score>best[0]: best=(score,(mx,my))
    if best: fixable.append((t["primitiveId"],net,L,x1,y1,x2,y2,best[1]))
    else: unfixable.append((t["primitiveId"],net,L,x1,y1,x2,y2))

print("fixable",len(fixable),"unfixable",len(unfixable))
for r in fixable[:8]: print("  FIX",r)
for r in unfixable[:8]: print("  UNFIX",r)

if not DRY:
    cmds=[]
    for pid,net,L,x1,y1,x2,y2,mid in fixable:
        n=chr(39)+net+chr(39)
        cmds.append("MSYS_NO_PATHCONV=1 easyeda pcb track-delete --ids %s --project 74CNN-BRD --doc 564310954c577de3 >/dev/null"%pid)
        for a,c in [((x1,y1),mid),(mid,(x2,y2))]:
            cmds.append("MSYS_NO_PATHCONV=1 easyeda pcb track --x1 %s --y1 %s --x2 %s --y2 %s --layer %d --width %s --net %s --project 74CNN-BRD --doc 564310954c577de3 >/dev/null"%(a[0],a[1],c[0],c[1],L,wid,n))
    fn="tools/route_b01/work/apply_angle_fix.sh"
    with open(fn,"w") as f:
        f.write("#!/bin/bash\nset -e\ncd /d/Document/tempPrj/74Series-CNN\n")
        f.write("\n".join(cmds)+"\n")
    print("wrote",fn,len(cmds),"commands")
