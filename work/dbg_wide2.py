import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
import router_v18 as R
mp,planp,net=sys.argv[1],sys.argv[2],sys.argv[3]
mm=R.Model(mp); masks=R.build_masks(mm)
plan=json.load(open(planp,encoding='utf-8'))
for e in plan:
    if e['net']==net or e.get('failed') or not e.get('lines'): continue
    k=mm.net_id[e['net']]
    for s in e['lines']:
        R.raster_seg(masks['trk'][s['Layer']],masks['trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.TRACK_INFLATE,k)
        R.raster_seg(masks['via_trk'][s['Layer']],masks['via_trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.VIA_TRK_INFLATE,k)
    for v in (e.get('vias') or []): R.mark_via(masks,v[0],v[1],k)
nid=mm.net_id[net]; p=mm.nets[net][0]
six=int(round(p['x']/R.STEP)); siy=int(round(p['y']/R.STEP))
ok,vok=R.build_ok(masks,nid)
# flood fill on L1 from start, count reachable cells
from collections import deque
seen=set([(six,siy)]); q=deque([(six,siy)])
while q:
    x,y=q.popleft()
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        nx,ny=x+dx,y+dy
        if 0<=nx<R.NX and 0<=ny<R.NY and (nx,ny) not in seen and ok[0,ny,nx]:
            seen.add((nx,ny)); q.append((nx,ny))
print('L1 reachable cells from start:',len(seen))
xs=[a for a,b in seen]; ys=[b for a,b in seen]
print('bbox x[%d,%d] y[%d,%d] (mil x[%d,%d] y[%d,%d])'%(min(xs),max(xs),min(ys),max(ys),min(xs)*10,max(xs)*10,min(ys)*10,max(ys)*10))
# is any TH layer reachable from the pocket via vok?
print('vok anywhere in pocket:',sum(1 for (a,b) in seen if vok[b,a]))
# show a coarse ascii of L1 over the whole connector area
print('coarse map L1 (X=blocked, .=free, S=start), 1 cell = 4 grid')
for y in range(siy+40,siy-40,-4):
    line=''
    for x in range(six-90,six+130,4):
        if not(0<=x<R.NX and 0<=y<R.NY): line+=' '; continue
        if (x,y)==(six,siy): line+='S'
        else: line+='.' if ok[0,y,x] else 'X'
    print('  %4d %s'%(y,line))
