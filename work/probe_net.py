# -*- coding: utf-8 -*-
"""单网探针（带路由器自己的日志）：为什么 no path。

usage: probe_net.py <model> <net> [--layer ...]
"""
import json
import os
import sys

sys.path.insert(0, 'D:/Document/tempPrj/74Series-CNN/.work_b04r_route_20261202/scripts')
os.chdir('D:/Document/tempPrj/74Series-CNN')
import router_v18 as R

model_path, net = sys.argv[1], sys.argv[2]
if len(sys.argv) > 3:
    R.STEP = float(sys.argv[3])
m = R.Model(model_path)
print('net', net, 'pads:')
for p in m.nets[net]:
    print('   ', p['des'], p['pad'], p['layer'], p['x'], p['y'], p.get('shape'))
masks = R.build_masks(m)
nid = m.net_id[net]
for (a, b, d) in R.mst_edges(m.nets[net]):
    pa, pb = m.nets[net][a], m.nets[net][b]
    print('edge %s.%s -> %s.%s d=%.0f' % (pa['des'], pa['pad'], pb['des'], pb['pad'], d))
    res = R.route_edge(m, masks, nid, pa, pb, lambda s: print(s, flush=True))
    print('   ->', 'OK' if res else 'NONE')
