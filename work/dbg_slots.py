import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
import router_v18 as R
mp,planp=sys.argv[1],sys.argv[2]
mm=R.Model(mp); masks=R.build_masks(mm)
plan=json.load(open(planp,encoding='utf-8'))
for e in plan:
    if e.get('failed') or not e.get('lines'): continue
    k=mm.net_id[e['net']]
    for s in e['lines']:
        R.raster_seg(masks['trk'][s['Layer']],masks['trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.TRACK_INFLATE,k)
        R.raster_seg(masks['via_trk'][s['Layer']],masks['via_trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.VIA_TRK_INFLATE,k)
    for v in (e.get('vias') or []): R.mark_via(masks,v[0],v[1],k)
print('PAD_INFLATE',R.PAD_INFLATE)
# vok is net-specific; use a dummy net id that matches nothing
nid=-1
ok,vok=R.build_ok(masks,nid)
x0,x1=int(sys.argv[3]),int(sys.argv[4]); y0,y1=int(sys.argv[5]),int(sys.argv[6])
cnt=sum(1 for y in range(y0,y1) for x in range(x0,x1) if vok[y,x])
print('vok cells in x[%d,%d] y[%d,%d]: %d'%(x0,x1,y0,y1,cnt))
print('map (V=vok free, T=track, #=pad, .=free no-via), 4mil cell, every 2')
for y in range(y1,y0,-2):
    line=''
    for x in range(x0,x1,2):
        if vok[y,x]: line+='V'
        elif masks['trk'][0,y,x]: line+='T'
        elif masks['pad_block'][0,y,x]: line+='#'
        else: line+='.'
    print('  %4d %s'%(y,line))
