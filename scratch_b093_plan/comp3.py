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

def exact_reach(net, max_states=60_000_000):
    val = r.net_val[net]
    own_t, own_v = r.own_sets(net)
    pads = [p for p in r.nets[net] if p.net == net]
    sp = pads[0]
    common = [l for l in sp.layers if l in pads[1].layers]
    sl = (common or sp.layers)[0]
    start = (sp.ix, sp.iy, sl)
    goals = {(p.ix, p.iy, l) for p in pads[1:] for l in p.layers}
    seen = {start}
    dq = deque([start])
    states = 0
    t0 = time.time()
    hit = None
    xmin, ymin, xmax, ymax = r.xmin, r.ymin, r.xmax, r.ymax
    track = [r.occ_track[l] for l in range(NL)]
    padc = [r.pad_count_track[l] for l in range(NL)]
    occv = [r.occ_via[l] for l in range(NL)]
    padv = [r.pad_count_via[l] for l in range(NL)]
    def blocked(l, idx):
        cnt = padc[l][idx]
        if cnt:
            if not (idx in own_t[l] and cnt == 1):
                return True
        v = track[l][idx]
        return v != 0 and v != val
    def viaok(idx):
        for l in range(NL):
            if padv[l][idx]:
                return False
            v = occv[l][idx]
            if v != 0 and v != val:
                return False
        return True
    while dq:
        ix, iy, l = dq.popleft()
        states += 1
        if (ix, iy, l) in goals:
            hit = (ix, iy, l); break
        x = xmin + ix * m.STEP; y = ymin + iy * m.STEP
        if x < xmin + m.EDGE_TRACK or x > xmax - m.EDGE_TRACK or y < ymin + m.EDGE_TRACK or y > ymax - m.EDGE_TRACK:
            continue
        for (dx, dy, _s) in m.DIRS:
            X, Y = ix + dx, iy + dy
            if X < 0 or Y < 0 or X >= nx or Y >= ny: continue
            nid = (X, Y, l)
            if nid in seen: continue
            if blocked(l, Y*nx+X): continue
            seen.add(nid); dq.append(nid)
        idx = iy*nx+ix
        if viaok(idx):
            for l2 in range(NL):
                if l2 == l: continue
                nid = (ix, iy, l2)
                if nid in seen: continue
                seen.add(nid); dq.append(nid)
    return hit, states, time.time()-t0, seen

nets = sys.argv[1].split(',')
for net in nets:
    hit, states, dt, seen = exact_reach(net)
    pads = [p for p in r.nets[net] if p.net == net]
    print('%-32s pads=%d hit=%s states=%d %.1fs' % (net, len(pads), hit is not None and hit[2], states, dt), flush=True)
