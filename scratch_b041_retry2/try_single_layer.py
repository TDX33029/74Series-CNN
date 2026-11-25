import json, math, sys, heapq, time
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/B04-1_CONV1_final.json'
NET='C1_ACC21'
dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{NET}))

def astar_single(L, startpad, goalpad, max_states=3000000):
    nx,ny,val=r.nx,r.ny,r.net_val[NET]
    gx0,gy0=r.gx(goalpad.ix),r.gy(goalpad.iy)
    own_t,_=r.own_sets(NET)
    def tb(idx):
        c=r.pad_count_track[L][idx]
        if c and not (idx in own_t[L] and c==1): return True
        v=r.occ_track[L][idx]
        return v!=0 and v!=val
    start=(startpad.ix,startpad.iy,L); goal=(goalpad.ix,goalpad.iy,L)
    if tb(startpad.iy*nx+startpad.ix): return None,'startblocked'
    heap=[(m.H_WEIGHT*math.hypot(r.gx(start[0])-gx0,r.gy(start[1])-gy0),0.0,start,-1)]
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
        x=r.gx(ix);y=r.gy(iy)
        for di,(dx,dy,step) in enumerate(m.DIRS):
            nxi,nyi=ix+dx,iy+dy
            if nxi<0 or nyi<0 or nxi>=nx or nyi>=ny: continue
            if tb(nyi*nx+nxi): continue
            nid=(nxi,nyi,L)
            if nid in closed: continue
            x2=r.gx(nxi);y2=r.gy(nyi)
            if x<r.xmin+m.EDGE_TRACK or x>r.xmax-m.EDGE_TRACK or y<r.ymin+m.EDGE_TRACK or y>r.ymax-m.EDGE_TRACK: continue
            add=step+(m.TURN_COST if d>=0 and d!=di else 0.0)
            ng=gc+add
            if ng<g.get(nid,1e18):
                g[nid]=ng;parent[nid]=node;heapq.heappush(heap,(ng+m.H_WEIGHT*math.hypot(x2-gx0,y2-gy0),ng,nid,di))
    return None,'unreachable'

pads={ (p.des,p.pin):p for p in r.nets[NET] }
refs=[('U14001','9'),('U7108','3'),('U7114','15')]
for L,pid in [(1,2),(0,1)]:
    ok=True; all_lines=[]
    for a,b in zip(refs,refs[1:]):
        t=time.time()
        pts,why=astar_single(L,pads[a],pads[b])
        print('layer',pid,a,'->',b,why,'%.1fs'%(time.time()-t),flush=True)
        if pts is None: ok=False; break
        lines,vias=r.path_to_plan(pts)
        all_lines += [{'Layer':L,'X1':x1,'Y1':y1,'X2':x2,'Y2':y2} for (l,x1,y1,x2,y2) in lines]
    if ok:
        X0,X1,Y0,Y1=0.0,3937.0079,-3228.3465,0.0
        mn=min(min(min(l['X1'],l['X2'])-X0,X1-max(l['X1'],l['X2']),min(l['Y1'],l['Y2'])-Y0,Y1-max(l['Y1'],l['Y2']))-5.0 for l in all_lines)
        print('  SUCCESS layer',pid,'segments',len(all_lines),'min edge %.1f'%mn)
        out=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_acc21_L%d.json'%pid
        json.dump([{'net':NET,'width':10.0,'lines':all_lines,'vias':[],'failed':False}],open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('  wrote',out)
