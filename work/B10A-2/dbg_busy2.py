import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
R.ASTAR_W=2.0
mm=R.Model('work/B10A-2/model.json')
n='ARGMAX_BUSY_N'
pins=mm.nets[n]
masks=R.build_masks(mm)
nid=mm.net_id[n]
plan=json.load(open('work/B10A-2/plan_raw.json',encoding='utf-8'))
cnt=0
for e in plan:
    if e['net']==n or e.get('failed') or not e.get('lines'): continue
    k=mm.net_id[e['net']]
    for s in e['lines']:
        R.raster_seg(masks['trk'][s['Layer']],masks['trk_net'][s['Layer']],s['X1'],s['Y1'],
                     s['X2'],s['Y2'],R.TRACK_INFLATE,k)
        R.raster_seg(masks['via_trk'][s['Layer']],masks['via_trk_net'][s['Layer']],
                     s['X1'],s['Y1'],s['X2'],s['Y2'],R.VIA_TRK_INFLATE,k)
    for v in (e.get('vias') or []):
        R.mark_via(masks,v[0],v[1],k)
    cnt+=1
print('seeded nets',cnt)
for idx,(a,b,d) in enumerate(R.mst_edges(pins)):
    pa,pb=pins[a],pins[b]
    print(f"== edge {idx}: {a}->{b} d={d:.0f} pa=({pa['x']},{pa['y']})L{pa['layer']} pb=({pb['x']},{pb['y']})L{pb['layer']}")
    R.ROUTE_LIMIT=8000000
    res=R.route_edge(mm,masks,nid,pa,pb,lambda s:print(s,flush=True))
    print('   result',None if res is None else (len(res[0]),len(res[1])))
