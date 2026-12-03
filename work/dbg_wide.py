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
print('start',six,siy,'cell free L1?',ok[0,siy,six])
for li in (0,1):
    print('L%d  x-%d..x+%d  y-%d..y+%d'%(R.LAYERS[li],8,8,6,6))
    for dy in range(-6,7):
        line=''
        for dx in range(-8,9):
            x,y=six+dx,siy+dy
            if not (0<=x<R.NX and 0<=y<R.NY): line+=' '; continue
            if masks['trk'][li,y,x] and masks['trk_net'][li,y,x]!=nid: line+='T'
            elif masks['pad_block'][li,y,x] and masks['pad_net'][li,y,x]!=nid: line+='#'
            else: line+='.'
        print(f'  y{siy+dy:4d} {line}')
