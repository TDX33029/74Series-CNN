import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
mp,net=sys.argv[1],sys.argv[2]
mm=R.Model(mp)
pins=mm.nets[net]
print(net,'pins',len(pins))
for p in pins: print('  ',(p['x'],p['y']),'L',p['layer'])
masks=R.build_masks(mm)
nid=mm.net_id[net]
R.ASTAR_W=2.0
for idx,(a,b,d) in enumerate(R.mst_edges(pins)):
    pa,pb=pins[a],pins[b]
    print(f'== edge {idx} {a}->{b} d={d:.0f}')
    R.ROUTE_LIMIT=8000000
    res=R.route_edge(mm,masks,nid,pa,pb,lambda s:print(s,flush=True))
    print('   ->',None if res is None else (len(res[0]),len(res[1])))
