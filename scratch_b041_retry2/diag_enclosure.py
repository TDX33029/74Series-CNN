import json, sys, math
from collections import deque
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
targets={'C1_ACC21','DATA1'}
r=m.Router(dump)
seed=build_seed(dump,targets)
r.seed_plan(seed)

def flood(net, des, pin, layer):
    pad=[p for p in r.nets[net] if p.des==des and p.pin==pin][0]
    own_t,own_v=r.own_sets(net)
    val=r.net_val[net]
    def tfree(l,idx):
        cnt=r.pad_count_track[l][idx]
        if cnt and not (idx in own_t[l] and cnt==1): return False
        v=r.occ_track[l][idx]
        return v==0 or v==val
    def vfree(idx):
        for ll in range(r.NL):
            if r.pad_count_via[ll][idx]: return False
            v=r.occ_via[ll][idx]
            if v!=0 and v!=val: return False
        return True
    idx0=pad.iy*r.nx+pad.ix
    q=deque([(idx0,layer)]); seen={(idx0,layer)}
    while q:
        idx,l=q.popleft()
        iy,ix=divmod(idx,r.nx)
        for dx,dy,step in m.DIRS:
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=r.nx or nyi>=r.ny: continue
            nid=nyi*r.nx+nxi
            if not tfree(l,nid): continue
            st=(nid,l)
            if st in seen: continue
            seen.add(st); q.append(st)
        if vfree(idx):
            for l2 in range(r.NL):
                if l2==l: continue
                st=(idx,l2)
                if st in seen: continue
                seen.add(st); q.append(st)
    return seen, pad

for net,des,pin,layer in [('C1_ACC21','R31034','2',1),('DATA1','R4004','2',1)]:
    seen,pad=flood(net,des,pin,layer)
    xs=[r.gx(i%r.nx) for i,l in seen]; ys=[r.gy(i//r.nx) for i,l in seen]
    print('=== %s pad %s.%s layer%d: reachable %d states, bbox x %.0f..%.0f y %.0f..%.0f'%(net,des,pin,layer,len(seen),min(xs),max(xs),min(ys),max(ys)))
    # check whether any other target pad of same net shares region
    for p in r.nets[net]:
        st=(p.iy*r.nx+p.ix,p.layers[0])
        print('   pad',p.des,p.pin,'reachable?',st in seen)

# ASCII map around first pad, layer 1 (PCB layer2), 5 mil grid
def ascii_map(net,des,pin,layer,half=30):
    pad=[p for p in r.nets[net] if p.des==des and p.pin==pin][0]
    own_t,_=r.own_sets(net); val=r.net_val[net]
    print('=== map around %s.%s (x=%.0f y=%.0f) layer idx %d, cols step 5mil'%(des,pin,pad.x,pad.y,layer))
    for dy in range(half,-half-1,-1):
        row=''
        for dx in range(-half,half+1):
            ix,iy=pad.ix+dx,pad.iy+dy
            if ix<0 or iy<0 or ix>=r.nx or iy>=r.ny: row+=' '; continue
            idx=iy*r.nx+ix
            cnt=r.pad_count_track[layer][idx]
            occ=r.occ_track[layer][idx]
            if cnt and not (idx in own_t[layer] and cnt==1): row+='#'
            elif occ and occ!=val: row+='X'
            elif cnt: row+='o'
            else: row+='.'
        print('%5d %s'%(int(pad.y+dy*5),row))
ascii_map('C1_ACC21','R31034','2',1,26)
ascii_map('DATA1','R4004','2',1,26)
