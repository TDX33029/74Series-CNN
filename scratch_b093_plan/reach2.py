import json, sys, time, math
from collections import deque, defaultdict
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
print('grid %dx%d NL=%d' % (nx, ny, NL), flush=True)

occT = np.stack([r.occ_track[l].reshape(ny, nx) for l in range(NL)])
occV = np.stack([r.occ_via[l].reshape(ny, nx) for l in range(NL)])
padT = np.stack([r.pad_count_track[l].reshape(ny, nx) for l in range(NL)])
padV = np.stack([r.pad_count_via[l].reshape(ny, nx) for l in range(NL)])
free_base = (padT == 0) & (occT == 0)
via_allowed = np.ones((ny, nx), bool)
for l in range(NL):
    via_allowed &= (padV[l] == 0) & (occV[l] == 0)
ix_lo = int(math.ceil(m.EDGE_TRACK / m.STEP)); ix_hi = nx - 1 - ix_lo
iy_lo = int(math.ceil(m.EDGE_TRACK / m.STEP)); iy_hi = ny - 1 - iy_lo
edge_ok = np.zeros((ny, nx), bool); edge_ok[iy_lo:iy_hi+1, ix_lo:ix_hi+1] = True

labels = []
offsets = []
tot = 0
for l in range(NL):
    lab, n = ndimage.label(free_base[l] & edge_ok, structure=np.ones((3, 3), int))
    labels.append(lab); offsets.append(tot); tot += n + 1
print('total label ids', tot, flush=True)

parent = list(range(tot))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[rb] = ra
ys, xs = np.nonzero(via_allowed & edge_ok)
for y, x in zip(ys, xs):
    base = None
    for l in range(NL):
        lb = labels[l][y, x]
        if lb == 0: continue
        k = offsets[l] + lb
        if base is None: base = k
        else: union(base, k)
rootsize = defaultdict(int)
for l in range(NL):
    sz = np.bincount(labels[l].ravel())
    for lb in range(1, len(sz)):
        rootsize[find(offsets[l] + lb)] += int(sz[lb])
print('merged components', len(rootsize), flush=True)

def own_masks(p):
    """own_t/own_v membership for a single pad (PAD_MARGIN)."""
    out = {}
    for l in p.layers:
        c = r._pad_cells(p, m.PAD_MARGIN)
        if not c: continue
        ix0, ix1, iy0, iy1, D = c
        ys2, xs2 = np.nonzero(D < m.PAD_MARGIN + 2.0)
        idx = (iy0 + ys2) * nx + (ix0 + xs2)
        out[l] = set(idx.tolist())
    return out

def pad_roots(pads):
    """Multi-source BFS through own cells + free cells; return reachable global roots and sizes."""
    ownT = [set() for _ in range(NL)]
    for p in pads:
        for l, s in own_masks(p).items():
            ownT[l] |= s
    # allowed cells: free_base or (cnt==1 and own)
    def allowed(l, idx):
        if free_base[l].reshape(-1)[idx]:
            return True
        if idx in ownT[l] and padT[l].reshape(-1)[idx] == 1:
            return True
        return False
    seen = set()
    dq = deque()
    for p in pads:
        for l in p.layers:
            idx = p.iy * nx + p.ix
            if allowed(l, idx):
                seen.add((l, idx)); dq.append((l, idx))
    roots = {}
    while dq:
        l, idx = dq.popleft()
        ix, iy = idx % nx, idx // nx
        if free_base[l][iy, ix] and edge_ok[iy, ix]:
            lb = labels[l][iy, ix]
            if lb:
                root = find(offsets[l] + lb)
                roots[root] = rootsize.get(root, 0)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0: continue
                X, Y = ix + dx, iy + dy
                if not (0 <= X < nx and 0 <= Y < ny): continue
                nidx = Y * nx + X
                if (l, nidx) in seen: continue
                if allowed(l, nidx):
                    seen.add((l, nidx)); dq.append((l, nidx))
        if via_allowed[iy, ix]:
            for l2 in range(NL):
                if l2 == l: continue
                if (l2, idx) in seen: continue
                if allowed(l2, idx):
                    seen.add((l2, idx)); dq.append((l2, idx))
    return roots, len(seen)

results = {}
for net in targets:
    pads = [p for p in r.nets[net] if p.net == net]
    per = []
    for p in pads:
        roots, nseen = pad_roots([p])
        per.append((p, roots, nseen))
    # intersection of all pads' root sets => all pads can meet in same component
    sets = [set(rt.keys()) for _, rt, _ in per]
    common = set.intersection(*sets) if sets else set()
    # pairwise chain feasibility
    chain_ok = all(sets[i] & sets[i + 1] or sets[i] for i in range(len(sets) - 1))
    best = max([max(rt.values()) for _, rt, _ in per if rt] or [0])
    results[net] = {'common': len(common), 'per': [(p.des, p.pin, len(rt), nseen) for p, rt, nseen in per], 'maxsize': best}
    print('%-32s common=%d %s' % (net, len(common), results[net]['per']), flush=True)

ok = [k for k, v in results.items() if v['common'] > 0]
print('\nREACHABLE(all pads one component): %d / %d' % (len(ok), len(results)))
print('NOT:', ','.join(k for k in results if k not in ok))
json.dump({k: {'common': v['common'], 'per': v['per'], 'maxsize': v['maxsize']} for k, v in results.items()},
          open('scratch_b093_plan/reachability.json', 'w', encoding='utf-8'), indent=1)
