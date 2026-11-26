import json, sys, time, math
import numpy as np
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

board = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(board, encoding='utf-8'))
targets = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))['needs_unplanned']
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))

net = sys.argv[1]
mx = int(sys.argv[2]) if len(sys.argv) > 2 else 6000000

pads = [p for p in r.nets[net] if p.net == net]
sp, gp = pads[0], pads[1]
val = r.net_val[net]
own_t, own_v = r.own_sets(net)
nx, ny, NL = r.nx, r.ny, r.NL

# Count how many start-component cells BFS can reach with exact A* rules
import collections
start_l = ([l for l in sp.layers if l in gp.layers] or sp.layers)[0]
print('start', sp.des, sp.ix, sp.iy, 'layer', start_l, 'goal', gp.des, gp.ix, gp.iy, gp.layers)

def is_free(l, ix, iy, via=False):
    idx = iy * nx + ix
    if via:
        if r.pad_count_via[l][idx]:
            return idx in own_v[l]
        v = r.occ_via[l][idx]
        return v == 0 or v == val
    if r.pad_count_track[l][idx]:
        if not (idx in own_t[l] and r.pad_count_track[l][idx] == 1):
            return False
    v = r.occ_track[l][idx]
    return v == 0 or v == val

# quick check: neighbours of start
print('start free track?', is_free(start_l, sp.ix, sp.iy))
for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
    x, y = sp.ix+dx, sp.iy+dy
    print('  nbr', dx, dy, 'free', is_free(start_l, x, y), 'padcnt', r.pad_count_track[start_l][y*nx+x], 'occ', r.occ_track[start_l][y*nx+x])

print('goal free track?', [(l, is_free(l, gp.ix, gp.iy)) for l in gp.layers])

t0 = time.time()
pts, why = r.route_pair(net, sp, gp, max_states=mx, h_weight=1.0)
print('h1.0 ->', why, 'pts', len(pts) if pts else 0, '%.1fs' % (time.time()-t0))
if pts is None:
    t0 = time.time()
    pts, why = r.route_pair(net, gp, sp, max_states=mx, h_weight=1.0)
    print('reverse ->', why, 'pts', len(pts) if pts else 0, '%.1fs' % (time.time()-t0))
