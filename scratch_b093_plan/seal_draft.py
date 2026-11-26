import json, sys, time, math
import numpy as np
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

board = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(board, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
residual = brief['current_residual_nets']
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL = r.nx, r.ny, r.NL

val2net = {v: k for k, v in r.net_val.items()}
padnet = {}
for p in r.pads:
    if p.net:
        padnet.setdefault((p.ix, p.iy), set()).add(p.net)

for net in targets:
    pads = [p for p in r.nets[net] if p.net == net]
    # find escape: BFS on the target net's allowed cells from each pad, limited radius 12 cells
    val = r.net_val[net]
    own_t, own_v = r.own_sets(net)
    def free(l, ix, iy):
        idx = iy*nx+ix
        cnt = r.pad_count_track[l][idx]
        if cnt:
            if not (idx in own_t[l] and cnt == 1):
                return False
        v = r.occ_track[l][idx]
        return v == 0 or v == val
    sealed = []
    for p in pads:
        found = None
        start = [(p.ix, p.iy, p.layers[0], 0)]
        seen = set()
        # BFS ignoring via for escape radius
        from collections import deque
        dq = deque([(p.ix, p.iy, p.layers[0], 0)])
        while dq:
            ix, iy, l, d = dq.popleft()
            if (ix, iy, l) in seen: continue
            seen.add((ix, iy, l))
            if d >= 10:
                continue
            for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
                X, Y = ix+dx, iy+dy
                if not (0 <= X < nx and 0 <= Y < ny): continue
                if free(l, X, Y):
                    found = (X, Y, l, d+1)
                    break
            if found: break
            for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
                X, Y = ix+dx, iy+dy
                if not (0 <= X < nx and 0 <= Y < ny): continue
                dq.append((X, Y, l, d+1))
        # Note: the pad's own cells are free, so "found" appears immediately. Instead check the first
        # non-own free cell at radius>=3 from pad centre.
        # redo properly below
    print('==', net, 'residual', residual.get(net))
