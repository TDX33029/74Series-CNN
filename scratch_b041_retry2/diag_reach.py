import json, math, sys
from collections import deque
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)

def bfs(net, des, pin, maxcells=2000000):
    pad=[p for p in r.nets[net] if p.des==des and p.pin==pin][0]
    l=pad.layers[0]
    own_t,own_v=r.own_sets(net)
    idx0=pad.iy*r.nx+pad.ix
    def tfree(l,idx):
        cnt=r.pad_count_track[l][idx]
        if cnt and not (idx in own_t[l] and cnt==1): return False
        v=r.occ_track[l][idx]
        return v==0 or v==r.net_val[net]
    def vfree(idx):
        for ll in range(r.NL):
            if r.pad_count_via[ll][idx]: return False
            v=r.occ_via[ll][idx]
            if v!=0 and v!=r.net_val[net]: return False
        return True
    q=deque([(idx0,l)]); seen={(idx0,l)}
    via_cells=[]
    minx=miny=1e18; maxx=maxy=-1e18
    while q and len(seen)<maxcells:
        idx,l=q.popleft()
        iy,ix=divmod(idx,r.nx)
        x,y=r.gx(ix),r.gy(iy)
        minx=min(minx,x);maxx=max(maxx,x);miny=min(miny,y);maxy=max(maxy,y)
        if vfree(idx): via_cells.append((x,y))
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nx2,ny2=ix+dx,iy+dy
            if nx2<0 or ny2<0 or nx2>=r.nx or ny2>=r.ny: continue
            nid=ny2*r.nx+nx2
            if not tfree(l,nid): continue
            st=(nid,l)
            if st in seen: continue
            seen.add(st); q.append(st)
    print('=== %s %s.%s layer %d'%(net,des,pin,l))
    print('  reachable track cells: %d  bbox=(%.0f,%.0f)-(%.0f,%.0f)'%(len(seen),minx,miny,maxx,maxy))
    print('  via-feasible cells in region: %d'%len(via_cells))
    if via_cells:
        print('  sample via sites:',[(round(a),round(b)) for a,b in via_cells[:10]])
    # does region touch far side?
    return seen

bfs('C1_ACC21','R31034','2')
bfs('DATA1','R4004','2')
