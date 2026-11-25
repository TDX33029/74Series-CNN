import json, math, sys, heapq
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed

DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/retry2/_stage3_before.json'
OUT=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_partial.json'
NET='C1_ACC21'
dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{NET}))

def astar(self, net, startpad, goalpad, max_states=4000000, h_weight=None):
    if h_weight is None: h_weight=m.H_WEIGHT
    nx,ny,NL=self.nx,self.ny,self.NL
    val=self.net_val[net]
    gx0,gy0=self.gx(goalpad.ix),self.gy(goalpad.iy)
    goal_nodes={(goalpad.ix,goalpad.iy,l) for l in goalpad.layers}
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
    if not starts: return None,'startblocked'
    heap=[]; g={}
    for s in starts:
        g[s]=0.0
        heapq.heappush(heap,(h_weight*math.hypot(self.gx(s[0])-gx0,self.gy(s[1])-gy0),0.0,s,-1))
    parent={}; closed=set(); states=0
    while heap:
        f,gc,node,d=heapq.heappop(heap)
        if node in closed: continue
        closed.add(node); states+=1
        if states>max_states: return None,'budget'
        ix,iy,l=node
        if node in goal_nodes:
            pts=[node]; cur=node
            while cur in parent: cur=parent[cur]; pts.append(cur)
            pts.reverse(); return pts,'ok'
        x=self.xmin+ix*m.STEP; y=self.ymin+iy*m.STEP
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            nid=(nxi,nyi,l)
            if nid in closed: continue
            idx=nyi*nx+nxi
            if tb(l,idx): continue
            x2=self.xmin+nxi*m.STEP; y2=self.ymin+nyi*m.STEP
            if x<self.xmin+m.EDGE_TRACK or x>self.xmax-m.EDGE_TRACK or y<self.ymin+m.EDGE_TRACK or y>self.ymax-m.EDGE_TRACK: continue
            add=step+(m.TURN_COST if d>=0 and d!=di else 0.0)
            if m.LAYER_PREF[l]==1 and dy!=0: add+=m.DIR_PENALTY
            elif m.LAYER_PREF[l]==2 and dx!=0: add+=m.DIR_PENALTY
            ng=gc+add
            if ng<g.get(nid,1e18):
                g[nid]=ng; parent[nid]=node
                heapq.heappush(heap,(ng+h_weight*math.hypot(x2-gx0,y2-gy0),ng,nid,di))
        if vf(ix,iy):
            for l2 in range(NL):
                if l2==l: continue
                nid=(ix,iy,l2)
                if nid in closed: continue
                ng=gc+m.VIA_COST
                if ng<g.get(nid,1e18):
                    g[nid]=ng; parent[nid]=node
                    heapq.heappush(heap,(ng+h_weight*math.hypot(x-gx0,y-gy0),ng,nid,-1))
    return None,'unreachable'

m.Router.route_pair=astar

# Only route the 3 TH pads; R31034.2 is sealed by existing copper -> leave to user
allpads=[p for p in r.nets[NET] if p.net==NET]
subset=[p for p in allpads if not (p.des=='R31034' and p.pin=='2')]
print('pads:',[(p.des,p.pin) for p in allpads],'-> subset',[(p.des,p.pin) for p in subset])
chain=r.chain_order(subset)
for a,b in zip(chain,chain[1:]):
    pts,why=r.route_pair(NET,a,b,max_states=4000000)
    print('pair %s.%s -> %s.%s : %s'%(a.des,a.pin,b.des,b.pin,why))
    if pts is None: sys.exit(2)
    lines,vias=r.path_to_plan(pts)
    r.add_net_route(NET,lines,vias)
print('tracks',r.stats['tracks'],'vias',r.stats['vias'],'len',round(r.stats['length'],1))
p=r.plan[NET]
X0,X1,Y0,Y1=0.0,3937.0079,-3228.3465,0.0
mn=1e9; worst=None
for ln in p['lines']:
    d=min(min(ln['X1'],ln['X2'])-X0,X1-max(ln['X1'],ln['X2']),min(ln['Y1'],ln['Y2'])-Y0,Y1-max(ln['Y1'],ln['Y2']))-5.0
    if d<mn: mn=d; worst=ln
print('min copper edge clearance: %.2f'%mn, worst)
from collections import Counter
c=Counter()
for ln in p['lines']:
    dx=ln['X2']-ln['X1']; dy=ln['Y2']-ln['Y1']
    if abs(dy)<1e-9: c['H']+=1
    elif abs(dx)<1e-9: c['V']+=1
    elif abs(abs(dx)-abs(dy))<1e-6: c['D45']+=1
    else: c['OTHER']+=1
print('angles',c)
json.dump([{'net':NET,'width':10.0,'lines':p['lines'],'vias':p['vias'],'failed':False}],
          open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
