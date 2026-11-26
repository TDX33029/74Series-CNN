import json, sys, time, math, heapq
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
pads = [p for p in r.nets[net] if p.net == net]
sp, gp = pads[0], pads[1]
val = r.net_val[net]
nx, ny, NL = r.nx, r.ny, r.NL
STEP = m.STEP

gx0, gy0 = r.gx(gp.ix), r.gy(gp.iy)
goal_nodes = {(gp.ix, gp.iy, l) for l in gp.layers}
own_t, own_v = r.own_sets(net)
vcache = {}

def track_blocked(l, idx):
    cnt = r.pad_count_track[l][idx]
    if cnt:
        if not (idx in own_t[l] and cnt == 1):
            return True
    v = r.occ_track[l][idx]
    return v != 0 and v != val

def via_ok_at(ix, iy):
    key = iy * nx + ix
    if key in vcache:
        return vcache[key]
    idx = iy * nx + ix
    ok = True
    for l in range(NL):
        if r.pad_count_via[l][idx]:
            ok = False; break
        v = r.occ_via[l][idx]
        if v != 0 and v != val:
            ok = False; break
    vcache[key] = ok
    return ok

sx, sy = sp.ix, sp.iy
common = [l for l in sp.layers if l in gp.layers]
start_l = (common or sp.layers)[0]
start = (sx, sy, start_l)
h0 = math.hypot(r.gx(sx) - gx0, r.gy(sy) - gy0)
hw = 1.0
heap = [(h0 * hw, 0.0, start, -1)]
g = {start: 0.0}
parent = {}
closed = set()
states = 0
gen_goal = False
xmin, ymin, xmax, ymax = r.xmin, r.ymin, r.xmax, r.ymax
while heap:
    f, gc, node, d = heapq.heappop(heap)
    if node in closed:
        continue
    closed.add(node)
    states += 1
    if node in goal_nodes:
        print('GOAL FOUND at states', states); break
    if states > 3000000:
        print('BUDGET at', states); break
    ix, iy, l = node
    x = xmin + ix * STEP
    y = ymin + iy * STEP
    for di, (dx, dy, step) in enumerate(m.DIRS):
        nxi = ix + dx; nyi = iy + dy
        if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= ny: continue
        nid = (nxi, nyi, l)
        if nid in closed: continue
        idx = nyi * nx + nxi
        if track_blocked(l, idx): continue
        x2 = xmin + nxi * STEP; y2 = ymin + nyi * STEP
        if x < xmin + m.EDGE_TRACK or x > xmax - m.EDGE_TRACK or y < ymin + m.EDGE_TRACK or y > ymax - m.EDGE_TRACK:
            continue
        add = step + (m.TURN_COST if d >= 0 and d != di else 0.0)
        if m.LAYER_PREF[l] == 1 and dy != 0: add += m.DIR_PENALTY
        elif m.LAYER_PREF[l] == 2 and dx != 0: add += m.DIR_PENALTY
        ng = gc + add
        if ng < g.get(nid, 1e18):
            g[nid] = ng; parent[nid] = node
            hh = math.hypot(x2 - gx0, y2 - gy0)
            heapq.heappush(heap, (ng + hw * hh, ng, nid, di))
    if via_ok_at(ix, iy):
        for l2 in range(NL):
            if l2 == l: continue
            nid = (ix, iy, l2)
            if nid in closed: continue
            ng = gc + m.VIA_COST
            if ng < g.get(nid, 1e18):
                g[nid] = ng; parent[nid] = node
                hh = math.hypot(x - gx0, y - gy0)
                heapq.heappush(heap, (ng + hw * hh, ng, nid, -1))

print('states', states, 'closed', len(closed), 'heap', len(heap))
ixs = [n[0] for n in closed]; iys = [n[1] for n in closed]
print('closed bbox ix', min(ixs), max(ixs), 'iy', min(iys), max(iys))
from collections import Counter
print('closed per layer', Counter(n[2] for n in closed))
print('start', start, 'goal', goal_nodes)
print('start blocked?', track_blocked(start_l, start[1]*nx+start[0]))
