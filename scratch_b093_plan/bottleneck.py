"""Bottleneck diagnostic for B09-3 FC2 unplanned nets.

For each target net: build the exact A* free-space mask (own-pad exemption honoured),
BFS from each pad, and characterise what separates the pads / seals each pad.
"""
import json, sys, time, math
from collections import deque, Counter, defaultdict
import numpy as np
from scipy import ndimage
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

occT = [r.occ_track[l].reshape(ny, nx) for l in range(NL)]
padT = [r.pad_count_track[l].reshape(ny, nx) for l in range(NL)]
occV = [r.occ_via[l].reshape(ny, nx) for l in range(NL)]
padV = [r.pad_count_via[l].reshape(ny, nx) for l in range(NL)]

# map occ value -> net name
val2net = {v: k for k, v in r.net_val.items()}

# pad index: for each (layer, cell) list pads whose margin covers it
padcells = defaultdict(list)   # (l, idx) -> [(net, des, pin)]
for p in r.pads:
    for l in p.layers:
        c = r._pad_cells(p, m.PAD_MARGIN)
        if not c:
            continue
        ix0, ix1, iy0, iy1, D = c
        ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
        for yy, xx in zip(ys, xs):
            padcells[(l, (iy0 + yy) * nx + (ix0 + xx))].append((p.net, p.des, p.pin))
print('pad cell index built: %d entries' % len(padcells), flush=True)

def own_sets_np(net):
    ownT = [set() for _ in range(NL)]
    for p in r.nets.get(net, []):
        for l in p.layers:
            c = r._pad_cells(p, m.PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
                for yy, xx in zip(ys, xs):
                    ownT[l].add((iy0 + yy) * nx + (ix0 + xx))
    return ownT

def bfs(net, ownT, starts, max_states=4_000_000):
    val = r.net_val[net]
    blocked = [None] * NL
    for l in range(NL):
        b = np.zeros((ny, nx), bool)
        b |= (padT[l] != 0)
        b |= (occT[l] != 0)
        blocked[l] = b
    seen = set()
    dq = deque()
    for (l, idx) in starts:
        if (l, idx) in seen:
            continue
        seen.add((l, idx)); dq.append((l, idx))
    while dq:
        l, idx = dq.popleft()
        if len(seen) > max_states:
            return seen, 'budget'
        ix, iy = idx % nx, idx // nx
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            X, Y = ix + dx, iy + dy
            if X < 0 or Y < 0 or X >= nx or Y >= ny:
                continue
            nidx = Y * nx + X
            if (l, nidx) in seen:
                continue
            if blocked[l][Y, X] and not (nidx in ownT[l] and padT[l][Y, X] == 1):
                continue
            seen.add((l, nidx)); dq.append((l, nidx))
        if padV[l][iy, ix] == 0 and occV[l][iy, ix] == 0:
            if all(r.pad_count_via[l2][idx] == 0 and r.occ_via[l2][idx] == 0 for l2 in range(NL)):
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    if (l2, idx) in seen:
                        continue
                    seen.add((l2, idx)); dq.append((l2, idx))
    return seen, 'exhausted'

report = {}
for net in targets:
    t0 = time.time()
    pads = [p for p in r.nets[net] if p.net == net]
    ownT = own_sets_np(net)
    val = r.net_val[net]
    # start from every own pad cell on every pad layer
    starts = []
    for p in pads:
        for l in p.layers:
            idx = p.iy * nx + p.ix
            if (padT[l][p.iy, p.ix] == 0 or idx in ownT[l]) and (occT[l][p.iy, p.ix] == 0 or occT[l][p.iy, p.ix] == val):
                starts.append((l, idx))
    seen, why = bfs(net, ownT, starts)
    # are all pads inside?
    padhit = []
    for p in pads:
        hit = any((l, p.iy * nx + p.ix) in seen for l in p.layers)
        padhit.append((p.des, p.pin, hit))
    reach = sum(1 for h in padhit if h[2])
    # wall cells: blocked cells adjacent to seen
    wall_cnt = Counter()
    wall_detail = Counter()
    for (l, idx) in seen:
        ix, iy = idx % nx, idx // nx
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            X, Y = ix + dx, iy + dy
            if X < 0 or Y < 0 or X >= nx or Y >= ny: continue
            nidx = Y * nx + X
            if (l, nidx) in seen: continue
            if not (padT[l][Y, X] != 0 or occT[l][Y, X] != 0): continue
            owner = None
            if occT[l][Y, X] != 0 and occT[l][Y, X] != val:
                owner = 'TRACK:' + (val2net.get(int(occT[l][Y, X]), '?'))
                wall_cnt['track'] += 1
            if padT[l][Y, X] != 0:
                cands = padcells.get((l, nidx), [])
                other = [(n, d, pn) for (n, d, pn) in cands
                         if n != net and (nidx not in ownT[l])]
                if other:
                    if owner is None:
                        wall_cnt['pad'] += 1
                    for (n, d, pn) in other[:3]:
                        wall_detail['PAD %s %.20s.%s' % (n, d, pn)] += 1
                elif owner is None:
                    wall_cnt['own_margin'] += 1
    report[net] = {'reach': reach, 'npads': len(pads), 'seen': len(seen), 'why': why,
                   'wall': dict(wall_cnt), 'wall_detail': wall_detail.most_common(12),
                   'pads': padhit, 'sec': round(time.time() - t0, 1)}
    print('%-32s pads %d/%d seen=%d wall=%s  %.1fs' % (
        net, reach, len(pads), len(seen), dict(wall_cnt), time.time() - t0), flush=True)

json.dump(report, open('scratch_b093_plan/bottleneck.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('\nwrote scratch_b093_plan/bottleneck.json')
