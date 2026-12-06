# Diagnostic: why does each target net fail against the A2 copper? DEBUG_SEAL=1
import json, sys, os, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R

mp = '.work_route_20261205/dumps/B08A_FC1_b5.json'
plan_path = '.work_route_20261205/out_v_tinsel/B08A_FC1_b5/run_A2/plan_A2.json'
tp = '.work_route_20261205/out_v_tinsel/B08A_FC1_b5/targets11.json'
os.environ['DEBUG_SEAL'] = '1'
R.ASTAR_W = 2.0
R.ROUTE_LIMIT = 8000000
mm = R.Model(mp)
plan = json.load(open(plan_path, encoding='utf-8'))
targets = json.load(open(tp, encoding='utf-8'))
pmap = {e['net']: e for e in plan if e.get('lines')}

def build(exclude):
    masks = R.build_masks(mm)
    for n, e in pmap.items():
        if n == exclude: continue
        k = mm.net_id[n]
        for s in e['lines']:
            R.raster_seg(masks['trk'][s['Layer']], masks['trk_net'][s['Layer']],
                         s['X1'], s['Y1'], s['X2'], s['Y2'], R.TRACK_INFLATE, k)
            R.raster_seg(masks['via_trk'][s['Layer']], masks['via_trk_net'][s['Layer']],
                         s['X1'], s['Y1'], s['X2'], s['Y2'], R.VIA_TRK_INFLATE, k)
        for v in (e.get('vias') or []):
            R.mark_via(masks, v[0], v[1], k)
    return masks

only = sys.argv[1:] or targets
out = {}
for n in only:
    nid = mm.net_id[n]
    pins = mm.nets[n]
    edges = [(pins[a], pins[b], d) for a, b, d in R.mst_edges(pins)]
    masks = build(n)
    buf = []
    ok = True
    for pa, pb, d in edges:
        r = R.route_edge(mm, masks, nid, pa, pb, buf.append)
        if r is None:
            ok = False
            break
        # commit into masks so multi-edge nets accumulate
        for (li, x1, y1, x2, y2) in r[0]:
            R.raster_seg(masks['trk'][li], masks['trk_net'][li], x1, y1, x2, y2, R.TRACK_INFLATE, nid)
            R.raster_seg(masks['via_trk'][li], masks['via_trk_net'][li], x1, y1, x2, y2, R.VIA_TRK_INFLATE, nid)
        for (x, y) in r[1]:
            R.mark_via(masks, x, y, nid)
    print('=== %s %s' % (n, 'OK' if ok else 'FAIL'), flush=True)
    for b in buf: print('   ', b, flush=True)
    out[n] = dict(ok=ok, log=buf)
json.dump(out, open('.work_route_20261205/tinsel_b5_probe/seal_diag.json', 'w'), indent=1)
