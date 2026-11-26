import json, sys, time, math
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed, LAYERS

board = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(board, encoding='utf-8'))
targets = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))['needs_unplanned']
targetset = set(targets)
seed = build_seed(dump, targetset)
t0 = time.time()
r = m.Router(dump)
print('init %.1fs grid %dx%d NL=%d' % (time.time()-t0, r.nx, r.ny, r.NL))
n = r.seed_plan(seed)
print('seeded', n, 'protected nets', len(r.protected))

# occupancy stats per layer
import numpy as np
for l in range(r.NL):
    occ = (r.occ_track[l] != 0).sum()
    padb = (r.pad_count_track[l] != 0).sum()
    print('layer %d: occ_track cells %d (%.1f%%), pad cells %d (%.1f%%)' % (
        l, occ, 100.0*occ/r.N, padb, 100.0*padb/r.N))

nets = sys.argv[1].split(',') if len(sys.argv) > 1 else targets[:3]
mx = int(sys.argv[2]) if len(sys.argv) > 2 else 400000
for net in nets:
    pads = [p for p in r.nets[net] if p.net == net]
    print('---', net, 'pads', [(p.des, p.pin, round(p.x,1), round(p.y,1), p.layers, p.kind, p.w, p.h) for p in pads])
    for i, p in enumerate(pads):
        l = p.layers[0]
        idx = p.iy * r.nx + p.ix
        print('  pad%d cell ix=%d iy=%d layer0free=%s padcnt=%d occ=%d' % (
            i, p.ix, p.iy, not r.pad_count_track[l][idx] and r.occ_track[l][idx]==0,
            r.pad_count_track[l][idx], r.occ_track[l][idx]))
    t0 = time.time()
    pts, why = r.route_pair(net, pads[0], pads[1], max_states=mx)
    print('  route %s %.1fs pts=%s' % (why, time.time()-t0, len(pts) if pts else 0))
    if pts:
        lines, vias = r.path_to_plan(pts)
        print('  lines', len(lines), 'vias', len(vias))
