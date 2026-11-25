import json, math, sys, heapq
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/retry2/_stage8.json'
OUT=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_l15.json'
NET='C1_ACC21'
dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)
# seed only OTHER nets as obstacles; existing ACC21 copper will be replaced
r.seed_plan(build_seed(dump,{NET}))

L=2  # plan index for PCB layer 15 (inner1)

def astar_single(self, net, startpad, goalpad, max_states=4000000, h_weight=None):
    if h_weight is None: h_weight=m.H_WEIGHT
    nx,ny,val=self.nx,self.ny,self.net_val[net]
    gx0,gy0=self.gx(goalpad.ix),self.gy(goalpad.iy)
    own_t,own_v=self.own_sets(net)
    def tb(idx):
        c=self.pad_count_track[L][idx]
        if c and not (idx in own_t[L] and c==1): return True
        v=self.occ_track[L][idx]
        return v!=0 and v!=val
    start=(startpad.ix,startpad.iy,L)
    goal=(goalpad.ix,goalpad.iy,L)
    if tb(startpad.iy*nx+startpad.ix): return None,'startblocked'
    heap=[(h_weight*math.hypot(self.gx(start[0])-gx0,self.gy(start[1])-gy0),0.0,start,-1)]
    g={start:0.0}; parent={}; closed=set(); states=0
    while heap:
        f,gc,node,d=heapq.heappop(heap)
        if node in closed: continue
        closed.add(node); states+=1
        if states>max_states: return None,'budget'
        ix,iy,l=node
        if node==goal:
            pts=[node];cur=node
            while cur in parent: cur=parent[cur]; pts.append(cur)
            pts.reverse(); return pts,'ok'
        x=self.xmin+ix*m.STEP;y=self.ymin+iy*m.STEP
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            nid=(nxi,nyi,L)
            if nid in closed: continue
            if tb(nyi*nx+nxi): continue
            x2=self.xmin+nxi*m.STEP;y2=self.ymin+nyi*m.STEP
            if x<self.xmin+m.EDGE_TRACK or x>self.xmax-m.EDGE_TRACK or y<self.ymin+m.EDGE_TRACK or y>self.ymax-m.EDGE_TRACK: continue
            add=step+(m.TURN_COST if d>=0 and d!=di else 0.0)
            ng=gc+add
            if ng<g.get(nid,1e18):
                g[nid]=ng;parent[nid]=node;heapq.heappush(heap,(ng+h_weight*math.hypot(x2-gx0,y2-gy0),ng,nid,di))
    return None,'unreachable'

pads={p.des:{} for p in r.nets[NET]}
for p in r.nets[NET]:
    pads[p.des][p.pin]=p
subset=['U14001.9','U7108.3','U7114.15']
def get(ref):
    d,pin=ref.split('.'); return pads[d][pin]
lines_all=[]; ok_all=True
for a_ref,b_ref in zip(subset,subset[1:]):
    a,b=get(a_ref),get(b_ref)
    pts,why=astar_single(r,NET,a,b)
    print(a_ref,'->',b_ref,':',why)
    if pts is None: ok_all=False; continue
    lines,vias=r.path_to_plan(pts)
    # force layer index L
    for (l,x1,y1,x2,y2) in lines:
        lines_all.append({'Layer':L,'X1':x1,'Y1':y1,'X2':x2,'Y2':y2})
if not ok_all: sys.exit(2)
X0,X1,Y0,Y1=0.0,3937.0079,-3228.3465,0.0
mn=1e9;worst=None
for ln in lines_all:
    d=min(min(ln['X1'],ln['X2'])-X0,X1-max(ln['X1'],ln['X2']),min(ln['Y1'],ln['Y2'])-Y0,Y1-max(ln['Y1'],ln['Y2']))-5.0
    if d<mn: mn=d;worst=ln
print('segments',len(lines_all),'min edge clr %.1f'%mn,worst)
json.dump([{'net':NET,'width':10.0,'lines':lines_all,'vias':[],'failed':False}],
          open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
