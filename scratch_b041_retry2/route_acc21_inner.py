import json, math, sys, heapq
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/retry2/_stage7.json'
OUT=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_inner.json'
NET='C1_ACC21'
dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{NET}))

def astar(self, net, startpad, goalpad, max_states=4000000, h_weight=None, goal_layer_idx=None):
    if h_weight is None: h_weight=m.H_WEIGHT
    nx,ny,NL=self.nx,self.ny,self.NL
    val=self.net_val[net]
    gx0,gy0=self.gx(goalpad.ix),self.gy(goalpad.iy)
    gls=[goal_layer_idx] if goal_layer_idx is not None else goalpad.layers
    goal_nodes={(goalpad.ix,goalpad.iy,l) for l in gls}
    own_t,own_v=self.own_sets(net)
    def tb(l,idx):
        c=self.pad_count_track[l][idx]
        if c and not (idx in own_t[l] and c==1): return True
        v=self.occ_track[l][idx]
        return v!=0 and v!=val
    def vf(ix,iy):
        idx=iy*nx+ix
        for l in range(NL):
            if self.pad_count_via[l][idx]: return False
            v=self.occ_via[l][idx]
            if v!=0 and v!=val: return False
        return True
    starts=[(startpad.ix,startpad.iy,l) for l in startpad.layers if not tb(l,startpad.iy*nx+startpad.ix)]
    heap=[];g={}
    for s in starts:
        g[s]=0.0; heapq.heappush(heap,(h_weight*math.hypot(self.gx(s[0])-gx0,self.gy(s[1])-gy0),0.0,s,-1))
    parent={};closed=set();states=0
    while heap:
        f,gc,node,d=heapq.heappop(heap)
        if node in closed: continue
        closed.add(node); states+=1
        if states>max_states: return None,'budget'
        ix,iy,l=node
        if node in goal_nodes:
            pts=[node];cur=node
            while cur in parent: cur=parent[cur]; pts.append(cur)
            pts.reverse(); return pts,'ok'
        x=self.xmin+ix*m.STEP;y=self.ymin+iy*m.STEP
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            nid=(nxi,nyi,l)
            if nid in closed: continue
            if tb(l,nyi*nx+nxi): continue
            x2=self.xmin+nxi*m.STEP;y2=self.ymin+nyi*m.STEP
            if x<self.xmin+m.EDGE_TRACK or x>self.xmax-m.EDGE_TRACK or y<self.ymin+m.EDGE_TRACK or y>self.ymax-m.EDGE_TRACK: continue
            add=step+(m.TURN_COST if d>=0 and d!=di else 0.0)
            if m.LAYER_PREF[l]==1 and dy!=0: add+=m.DIR_PENALTY
            elif m.LAYER_PREF[l]==2 and dx!=0: add+=m.DIR_PENALTY
            ng=gc+add
            if ng<g.get(nid,1e18):
                g[nid]=ng;parent[nid]=node;heapq.heappush(heap,(ng+h_weight*math.hypot(x2-gx0,y2-gy0),ng,nid,di))
        if vf(ix,iy):
            for l2 in range(NL):
                if l2==l: continue
                nid=(ix,iy,l2)
                if nid in closed: continue
                ng=gc+m.VIA_COST
                if ng<g.get(nid,1e18):
                    g[nid]=ng;parent[nid]=node;heapq.heappush(heap,(ng+h_weight*math.hypot(x-gx0,y-gy0),ng,nid,-1))
    return None,'unreachable'
m.Router.route_pair=astar

def pad(des,pin):
    return [p for p in r.nets[NET] if p.des==des and p.pin==pin][0]
a=pad('U7108','3'); b=pad('U7114','15')
pts,why=astar(r,NET,a,b,goal_layer_idx=2)
print('route U7108.3 -> U7114.15 goal layer idx2:',why)
if pts is None: sys.exit(2)
lines,vias=r.path_to_plan(pts)
print('new leg lines',len(lines),'vias',vias)
# keep first leg from existing plan (first 7 lines) - re-derive from current board copper? Use stored plan_acc21_h minus last 7
old=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_h.json',encoding='utf-8'))[0]['lines']
first_leg=old[:7]
print('first leg end',first_leg[-1])
all_lines=[{'Layer':l,'X1':x1,'Y1':y1,'X2':x2,'Y2':y2} for (l,x1,y1,x2,y2) in lines]
outlines=first_leg+all_lines
for ln in outlines[-8:]: print(' ',ln)
json.dump([{'net':NET,'width':10.0,'lines':outlines,'vias':[[v[0],v[1]] for v in vias],'failed':False}],
          open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,'lines',len(outlines),'vias',vias)
