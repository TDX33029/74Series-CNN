import json, sys, math, heapq
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/B04-1_CONV1_final.json'
OUT=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_L16_clean.json'
NET='C1_ACC21'; L=3  # plan idx -> pcb layer 16
dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{NET}))
nx,ny,val=r.nx,r.ny,r.net_val[NET]
own_t,_=r.own_sets(NET)
used=set()   # cells consumed by earlier legs (same net) -> blocked for later legs

def tb(idx, allow_start=False):
    c=r.pad_count_track[L][idx]
    if c and not (idx in own_t[L] and c==1): return True
    v=r.occ_track[L][idx]
    if v!=0 and v!=val: return True
    if idx in used: return True
    return False

def astar(a,b):
    gx0,gy0=r.gx(b.ix),r.gy(b.iy)
    sidx=a.iy*nx+a.ix
    if tb(sidx): return None,'startblocked'
    start=(a.ix,a.iy); goal=(b.ix,b.iy)
    heap=[(m.H_WEIGHT*math.hypot(r.gx(start[0])-gx0,r.gy(start[1])-gy0),0.0,start,-1)]
    g={start:0.0}; parent={}; closed=set(); states=0
    while heap:
        f,gc,node,d=heapq.heappop(heap)
        if node in closed: continue
        closed.add(node); states+=1
        if states>6000000: return None,'budget'
        ix,iy=node
        if node==goal:
            pts=[node];cur=node
            while cur in parent: cur=parent[cur]; pts.append(cur)
            pts.reverse(); return pts,'ok'
        x,y=r.gx(ix),r.gy(iy)
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            nid=(nxi,nyi)
            if nid in closed: continue
            idx=nyi*nx+nxi
            if tb(idx): continue
            x2,y2=r.gx(nxi),r.gy(nyi)
            if x<r.xmin+m.EDGE_TRACK or x>r.xmax-m.EDGE_TRACK or y<r.ymin+m.EDGE_TRACK or y>r.ymax-m.EDGE_TRACK: continue
            add=step+(m.TURN_COST if d>=0 and d!=di else 0.0)
            ng=gc+add
            if ng<g.get(nid,1e18):
                g[nid]=ng;parent[nid]=node;heapq.heappush(heap,(ng+m.H_WEIGHT*math.hypot(x2-gx0,y2-gy0),ng,nid,di))
    return None,'unreachable'

pads={(p.des,p.pin):p for p in r.nets[NET]}
seq=[('U14001','9'),('U7108','3'),('U7114','15')]
all_lines=[]
ok=True
for sa,sb in zip(seq,seq[1:]):
    pts,why=astar(pads[sa],pads[sb])
    print(sa,'->',sb,why, len(pts) if pts else '')
    if not pts: ok=False; break
    # occupancy: mark path cells as used, but keep the goal pad center free for the next leg
    for (ix,iy) in pts[:-1]:
        used.add(iy*nx+ix)
    lines,vias=r.path_to_plan([(ix,iy,L) for (ix,iy) in pts])
    for (l,x1,y1,x2,y2) in lines:
        all_lines.append({'Layer':L,'X1':x1,'Y1':y1,'X2':x2,'Y2':y2})
if not ok: sys.exit(2)
# ensure exact pad-center endpoints on first & last
all_lines[0]['X1'],all_lines[0]['Y1']=1450.0,-2581.6
all_lines[-1]['X2'],all_lines[-1]['Y2']=2216.0,-2475.6
print('segments',len(all_lines))
for l in all_lines[:3]+all_lines[-3:]: print(' ',l)
json.dump([{'net':NET,'width':10.0,'lines':all_lines,'vias':[],'failed':False}],open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
