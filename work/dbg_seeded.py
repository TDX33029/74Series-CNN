import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
mp,planp,net=sys.argv[1],sys.argv[2],sys.argv[3]
mm=R.Model(mp)
masks=R.build_masks(mm)
plan=json.load(open(planp,encoding='utf-8'))
n_seed=0
for e in plan:
    if e['net']==net or e.get('failed') or not e.get('lines'): continue
    k=mm.net_id[e['net']]
    for s in e['lines']:
        R.raster_seg(masks['trk'][s['Layer']],masks['trk_net'][s['Layer']],s['X1'],s['Y1'],
                     s['X2'],s['Y2'],R.TRACK_INFLATE,k)
        R.raster_seg(masks['via_trk'][s['Layer']],masks['via_trk_net'][s['Layer']],
                     s['X1'],s['Y1'],s['X2'],s['Y2'],R.VIA_TRK_INFLATE,k)
    for v in (e.get('vias') or []):
        R.mark_via(masks,v[0],v[1],k)
    n_seed+=1
print('seeded',n_seed,'nets; target',net)
pins=mm.nets[net]
for p in pins: print('  pad',(p['x'],p['y']),'L',p['layer'])
R.ASTAR_W=2.0
nid=mm.net_id[net]
for idx,(a,b,d) in enumerate(R.mst_edges(pins)):
    pa,pb=pins[a],pins[b]
    print(f'== edge {idx} {a}->{b} d={d:.0f}')
    R.ROUTE_LIMIT=8000000
    res=R.route_edge(mm,masks,nid,pa,pb,lambda s:print(s,flush=True))
    print('   ->',None if res is None else (len(res[0]),len(res[1])))
