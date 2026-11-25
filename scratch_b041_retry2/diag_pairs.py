import json, sys, time
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed, LAYERS

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
targets=['C1_ACC21','DATA1']
seed=build_seed(dump,set(targets))
r=m.Router(dump)
r.seed_plan(seed)
for net in targets:
    pads=[p for p in r.nets[net] if p.net==net]
    chain=r.chain_order(pads)
    print('=== net',net,'chain',[(p.des,p.pin,p.layers) for p in chain])
    for a,b in zip(chain,chain[1:]):
        t=time.time()
        pts,why=r.route_pair(net,a,b,max_states=3000000)
        print('  pair %s.%s -> %s.%s : %s (%.1fs) pts=%s'%(a.des,a.pin,b.des,b.pin,why,time.time()-t,len(pts) if pts else None))
