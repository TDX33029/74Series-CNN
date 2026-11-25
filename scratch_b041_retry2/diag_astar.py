import json, sys, math
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)
seed=build_seed(dump,{'C1_ACC21','DATA1'})
r.seed_plan(seed)

# monkeypatch route_pair copy with diagnostics on goal presence in closed
orig=m.Router.route_pair
import heapq
def patched(self, net, startpad, goalpad, max_states=1200000, h_weight=None):
    nx, ny, NL = self.nx, self.ny, self.NL
    val = self.net_val[net]
    hw = m.H_WEIGHT if h_weight is None else h_weight
    gx0, gy0 = self.gx(goalpad.ix), self.gy(goalpad.iy)
    goal_nodes = {(goalpad.ix, goalpad.iy, l) for l in goalpad.layers}
    own_t, own_v = self.own_sets(net)
    def track_blocked(l, idx):
        cnt = self.pad_count_track[l][idx]
        if cnt and not (idx in own_t[l] and cnt == 1): return True
        v = self.occ_track[l][idx]
        return v != 0 and v != val
    sx, sy = startpad.ix, startpad.iy
    common=[l for l in startpad.layers if l in goalpad.layers]
    start_l=(common or startpad.layers)[0]
    start=(sx,sy,start_l)
    print('  start',start,'goal',goal_nodes,'goal blocked?',[(g[2], track_blocked(g[2], g[1]*nx+g[0])) for g in goal_nodes])
    closed=set()
    # BFS (no heuristic) from start with same rules
    from collections import deque
    q=deque([start]); closed.add(start); via_ok=0
    while q:
        (ix,iy,l)=q.popleft()
        if (ix,iy,l) in goal_nodes:
            print('  FOUND goal, expanded',len(closed)); return None,'found'
        for dx,dy,step in m.DIRS:
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            nid=(nxi,nyi,l)
            if nid in closed: continue
            idx=nyi*nx+nxi
            if track_blocked(l,idx): continue
            closed.add(nid); q.append(nid)
        k=iy*nx+ix
        ok=True
        for ll in range(NL):
            if self.pad_count_via[ll][k]: ok=False;break
            v=self.occ_via[ll][k]
            if v!=0 and v!=val: ok=False;break
        if ok:
            for l2 in range(NL):
                if l2==l: continue
                nid=(ix,iy,l2)
                if nid in closed: continue
                closed.add(nid); q.append(nid)
    print('  EXHAUSTED, expanded',len(closed),' goal in closed?',goal_nodes & closed)
    return None,'unreachable'
m.Router.route_pair=patched
for net,des,pin in [('C1_ACC21','R31034','2'),('DATA1','R4004','2')]:
    pads=[p for p in r.nets[net] if p.net==net]
    chain=r.chain_order(pads)
    for a,b in zip(chain,chain[1:]):
        print('===',net,a.des,a.pin,'->',b.des,b.pin)
        pts,why=patched(r,net,a,b)
        if pts: print('  pts',len(pts))
