# probe: can each of the 11 target nets route on a completely empty board?
import json, sys, time, os
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R

mp = '.work_route_20261205/dumps/B08A_FC1_b5.json'
tp = '.work_route_20261205/out_v_tinsel/B08A_FC1_b5/targets11.json'
R.ASTAR_W = 2.0
R.ROUTE_LIMIT = 8000000
mm = R.Model(mp)
masks = R.build_masks(mm)
targets = json.load(open(tp, encoding='utf-8'))
only = sys.argv[1:] or targets
res = {}
for n in only:
    nid = mm.net_id[n]
    pins = mm.nets[n]
    edges = [(pins[a], pins[b], d) for a, b, d in R.mst_edges(pins)]
    segs, vias, ok = [], [], True
    t0 = time.time()
    for pa, pb, d in edges:
        r = R.route_edge(mm, masks, nid, pa, pb, lambda s: print('   ', s, flush=True))
        if r is None:
            ok = False
            break
        segs.extend(r[0]); vias.extend(r[1])
    dt = time.time() - t0
    print(f'{n}: {"OK" if ok else "FAIL"} segs={len(segs)} vias={len(vias)} {dt:.1f}s', flush=True)
    res[n] = dict(ok=ok, segs=len(segs), vias=len(vias), t=round(dt,1))
json.dump(res, open('.work_route_20261205/tinsel_b5_probe/probe_empty.json','w'), indent=1)
