import json,os,sys
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
R.ASTAR_W=2.0
m_model=R.Model('work/B10A-2/model.json')
n='ARGMAX_BUSY_N'
pins=m_model.nets[n]
print('pins:')
for i,p in enumerate(pins):
    print(f"  {i} ref={p.get('ref')} pin={p.get('pin')} ({p['x']},{p['y']}) L{p['layer']} {p.get('w')}x{p.get('h')} net={p.get('net')}")
masks=R.build_masks(m_model)
nid=m_model.net_id[n]
for idx,(a,b,d) in enumerate(R.mst_edges(pins)):
    pa,pb=pins[a],pins[b]
    print(f"== edge {idx}: {a}->{b} d={d:.0f}")
    R.ROUTE_LIMIT=3000000
    res=R.route_edge(m_model,masks,nid,pa,pb,lambda s:print(s,flush=True))
    print('   result',None if res is None else (len(res[0]),len(res[1])))
