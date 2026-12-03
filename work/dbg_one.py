import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
mp,planp,net=sys.argv[1],sys.argv[2],sys.argv[3]
ti=float(sys.argv[4]); pi=float(sys.argv[5])
R.TRACK_INFLATE=ti; R.PAD_INFLATE=pi
mm=R.Model(mp); masks=R.build_masks(mm)
plan=json.load(open(planp,encoding='utf-8'))
for e in plan:
    if e['net']==net or e.get('failed') or not e.get('lines'): continue
    k=mm.net_id[e['net']]
    for s in e['lines']:
        R.raster_seg(masks['trk'][s['Layer']],masks['trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.TRACK_INFLATE,k)
        R.raster_seg(masks['via_trk'][s['Layer']],masks['via_trk_net'][s['Layer']],s['X1'],s['Y1'],s['X2'],s['Y2'],R.VIA_TRK_INFLATE,k)
    for v in (e.get('vias') or []): R.mark_via(masks,v[0],v[1],k)
pins=mm.nets[net]; nid=mm.net_id[net]
print('track',ti,'pad',pi,'pins',[(p['x'],p['y'],p['layer']) for p in pins])
R.ROUTE_LIMIT=8000000
for a,b,d in R.mst_edges(pins):
    print('edge',a,b,round(d))
    r=R.route_edge(mm,masks,nid,pins[a],pins[b],lambda s:print(s,flush=True))
    print('  ->',None if r is None else (len(r[0]),len(r[1])))
