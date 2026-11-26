import json, sys, time, math
from collections import deque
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
nx, ny, NL = r.nx, r.ny, r.NL

net = sys.argv[1]
pads = [p for p in r.nets[net] if p.net == net]
sp, gp = pads[0], pads[1]
val = r.net_val[net]
own_t, own_v = r.own_sets(net)

def blocked(l, idx):
    cnt = r.pad_count_track[l][idx]
    if cnt:
        if not (idx in own_t[l] and cnt == 1):
            return True
    v = r.occ_track[l][idx]
    return v != 0 and v != val

start = (sp.ix, sp.iy, sp.layers[0])
goal = {(gp.ix, gp.iy, l) for l in gp.layers}
seen = {start}
dq = deque([start])
found = None
t0 = time.time()
while dq:
    ix, iy, l = dq.popleft()
    if (ix, iy, l) in goal:
        found = (ix, iy, l); break
    for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
        X, Y = ix+dx, iy+dy
        if not (0 <= X < nx and 0 <= Y < ny): continue
        if (X, Y, l) in seen: continue
        if blocked(l, Y*nx+X): continue
        seen.add((X, Y, l)); dq.append((X, Y, l))
print('BFS same-layer only: found', found, 'seen', len(seen), '%.1fs' % (time.time()-t0))
print('start blocked?', blocked(start[2], start[1]*nx+start[0]), 'goal blocked?', [blocked(l, gp.iy*nx+gp.ix) for l in gp.layers])
# count free dirs around start
for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
    print(' nbr', dx, dy, 'blocked', blocked(start[2], (start[1]+dy)*nx+(start[0]+dx)))
