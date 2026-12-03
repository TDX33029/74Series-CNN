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
nid=mm.net_id[net]
pins=mm.nets[net]
p=pins[0]
six=int(round(p['x']/R.STEP)); siy=int(round(p['y']/R.STEP))
ok,vok=R.build_ok(masks,nid)
print('net',net,'start cell',six,siy,'layer',p['layer'],'PAD_INFLATE',R.PAD_INFLATE,'TRACK_INFLATE',R.TRACK_INFLATE)
print('NX NY',R.NX,R.NY,'layers',R.LAYERS)
for li in range(R.NL):
    print(' L%d'%R.LAYERS[li])
    for dy in (-2,-1,0,1,2):
        row=[]
        for dx in (-2,-1,0,1,2):
            x,y=six+dx,siy+dy
            b=maskb=masks['pad_block'][li,y,x]; pn=masks['pad_net'][li,y,x]
            t=masks['trk'][li,y,x]; tn=masks['trk_net'][li,y,x]
            row.append(f"{'o' if ok[li,y,x] else 'X'}{'p'+str(pn) if b else '--'}{'t'+str(tn) if t else ''}")
        print('   ',' '.join(f'{c:>8s}' for c in row))
print('vok at start',vok[siy,six])
