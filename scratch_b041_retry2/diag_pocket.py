import json, sys
from collections import deque
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/retry2/_stage2_before.json',encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{'DATA1'}))
def bfs(net,des,pin):
    pad=[p for p in r.nets[net] if p.des==des and p.pin==pin][0]
    own_t,own_v=r.own_sets(net); val=r.net_val[net]
    def tf(l,idx):
        c=r.pad_count_track[l][idx]
        if c and not (idx in own_t[l] and c==1): return False
        v=r.occ_track[l][idx]
        return v==0 or v==val
    def vf(idx):
        for ll in range(r.NL):
            if r.pad_count_via[ll][idx]: return False
            v=r.occ_via[ll][idx]
            if v!=0 and v!=val: return False
        return True
    q=deque([(pad.iy*r.nx+pad.ix,l) for l in pad.layers]); seen=set(q)
    while q:
        idx,l=q.popleft(); iy,ix=divmod(idx,r.nx)
        for dx,dy,_ in m.DIRS:
            nx2,ny2=ix+dx,iy+dy
            if nx2<0 or ny2<0 or nx2>=r.nx or ny2>=r.ny: continue
            nid=ny2*r.nx+nx2
            if not tf(l,nid): continue
            st=(nid,l)
            if st in seen: continue
            seen.add(st); q.append(st)
        if vf(idx):
            for l2 in range(r.NL):
                st=(idx,l2)
                if st not in seen: seen.add(st); q.append(st)
    xs=[r.gx(i%r.nx) for i,l in seen]; ys=[r.gy(i//r.nx) for i,l in seen]
    print('%s %s.%s: states=%d bbox x %.1f..%.1f y %.1f..%.1f layers=%s'%(net,des,pin,len(seen),min(xs),max(xs),min(ys),max(ys),sorted({l for i,l in seen})))
    return seen
a=bfs('DATA1','U7123','17')
b=bfs('DATA1','R4004','2')
print('overlap',len(a&b))
for net,des,pin in [('DATA1','J20301','58'),('DATA1','U7050','5')]:
    s=bfs(net,des,pin)
    print('  intersects U7123 pocket:',bool(s&a),' with R4004 pocket:',bool(s&b))
