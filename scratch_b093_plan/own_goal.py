import json, sys, time, math
from collections import deque
import numpy as np
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL = r.nx, r.ny, r.NL

def own_cells(p):
    out = {}
    for l in p.layers:
        c = r._pad_cells(p, m.PAD_MARGIN)
        if not c: continue
        ix0, ix1, iy0, iy1, D = c
        ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
        out[l] = set(((iy0+yy)*nx + (ix0+xx)) for yy, xx in zip(ys, xs))
    return out

def diag(net):
    val = r.net_val[net]
    pads = [p for p in r.nets[net] if p.net == net]
    own = [own_cells(p) for p in pads]
    ownall = [set() for _ in range(NL)]
    for o in own:
        for l, s in o.items():
            ownall[l] |= s
    padsets = [set(o.get(p.layers[0], set())) if False else None for o in own]
    # free predicate identical to A*
    def blocked(l, idx):
        cnt = r.pad_count_track[l][idx]
        if cnt:
            if not (idx in ownall[l] and cnt == 1):
                return True
        v = r.occ_track[l][idx]
        return v != 0 and v != val
    def viaok(idx):
        for l in range(NL):
            if r.pad_count_via[l][idx]:
                return False
            v = r.occ_via[l][idx]
            if v != 0 and v != val:
                return False
        return True
    # sources: own cells of pad0 that are not blocked
    srcset = own[0]
    goals = own[1]
    seen = set()
    dq = deque()
    for l, s in srcset.items():
        for idx in s:
            if not blocked(l, idx) and (l, idx) not in seen:
                seen.add((l, idx)); dq.append((l, idx))
    hit = None
    t0 = time.time()
    while dq:
        l, idx = dq.popleft()
        if idx in goals.get(l, ()) or any(idx in goals.get(l2, ()) for l2 in range(NL)):
            # require same layer or a via at this cell
            same = l in goals and idx in goals[l]
            if same:
                hit = (l, idx); break
            if viaok(idx) and any(idx in goals.get(l2, ()) for l2 in range(NL)):
                hit = (l, idx); break
        ix, iy = idx % nx, idx // nx
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            X, Y = ix+dx, iy+dy
            if X < 0 or Y < 0 or X >= nx or Y >= ny: continue
            nidx = Y*nx + X
            if (l, nidx) in seen: continue
            if blocked(l, nidx): continue
            seen.add((l, nidx)); dq.append((l, nidx))
        if viaok(iy*nx+ix):
            for l2 in range(NL):
                if l2 == l: continue
                if (l2, idx) in seen: continue
                if blocked(l2, idx): continue
                seen.add((l2, idx)); dq.append((l2, idx))
    # measure distance from reached set to goal own cells
    mind = None
    if hit is None:
        goalcells = []
        for l, s in goals.items():
            for idx in s:
                goalcells.append((l, idx % nx, idx // nx))
        for (l, idx) in seen:
            ix, iy = idx % nx, idx // nx
            for (l2, gx, gy) in goalcells:
                d = max(abs(ix-gx), abs(iy-gy))
                if mind is None or d < mind:
                    mind = d
    return hit, len(seen), mind, time.time()-t0

nets = sys.argv[1].split(',') if len(sys.argv) > 1 else targets
n_ok = 0
for net in nets:
    hit, seen, mind, dt = diag(net)
    if hit: n_ok += 1
    print('%-32s own-goal=%s seen=%d gap=%s %.1fs' % (net, bool(hit), seen, mind, dt), flush=True)
print('\nOWN-CELL GOAL reachable: %d / %d' % (n_ok, len(nets)))
