import json, sys, time, math
import numpy as np
from scipy import ndimage
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

board = sys.argv[1] if len(sys.argv) > 1 else 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
dump = json.load(open(board, encoding='utf-8'))
t0 = time.time()
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL = r.nx, r.ny, r.NL
print('init %.1fs grid %dx%d NL=%d' % (time.time() - t0, nx, ny, NL), flush=True)

occT = np.stack([r.occ_track[l].reshape(ny, nx) for l in range(NL)])
occV = np.stack([r.occ_via[l].reshape(ny, nx) for l in range(NL)])
padT = np.stack([r.pad_count_track[l].reshape(ny, nx) for l in range(NL)])
padV = np.stack([r.pad_count_via[l].reshape(ny, nx) for l in range(NL)])

freeT = (padT == 0) & (occT == 0)
via_ok = np.ones((ny, nx), bool)
for l in range(NL):
    via_ok &= (padV[l] == 0) & (occV[l] == 0)

# edge margins: A* rejects positions within EDGE_TRACK of bbox edges
ix_lo = int(math.ceil(m.EDGE_TRACK / m.STEP))
ix_hi = nx - 1 - ix_lo
iy_lo = int(math.ceil(m.EDGE_TRACK / m.STEP))
iy_hi = ny - 1 - iy_lo
edge_ok = np.zeros((ny, nx), bool)
edge_ok[iy_lo:iy_hi + 1, ix_lo:ix_hi + 1] = True

labels = []
for l in range(NL):
    lab, n = ndimage.label(freeT[l] & edge_ok, structure=np.ones((3, 3), int))
    labels.append(lab)
    sizes = np.bincount(lab.ravel())
    big = (sizes[1:] > 100).sum()
    print('layer %d: components %d (size>100: %d), free cells %d' % (l, n, big, freeT[l].sum()), flush=True)

# union-find over (layer, label)
maxlab = max(int(lab.max()) for lab in labels)
parent = list(range(NL * (maxlab + 1)))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra

def key(l, lab):
    return l * (maxlab + 1) + lab

ys, xs = np.nonzero(via_ok & edge_ok)
t0 = time.time()
nunion = 0
for y, x in zip(ys, xs):
    base = None
    for l in range(NL):
        lb = labels[l][y, x]
        if lb == 0:
            continue
        k = key(l, lb)
        if base is None:
            base = k
        else:
            union(base, k)
            nunion += 1
print('via cells %d unions %d %.1fs' % (len(ys), nunion, time.time() - t0), flush=True)

# union-find over pad-adjacent free cells is implicit; for each pad compute reachable component set
def pad_access(p):
    """Return set of global component roots adjacent to this pad's own region, plus layer info."""
    out = {}
    for l in p.layers:
        c = r._pad_cells(p, m.PAD_MARGIN)
        if not c:
            continue
        ix0, ix1, iy0, iy1, D = c
        own = (D < m.PAD_MARGIN + 2.0)
        ys2, xs2 = np.nonzero(own)
        cells = set()
        for yy, xx in zip(ys2, xs2):
            X, Y = ix0 + xx, iy0 + yy
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    a, b = X + dx, Y + dy
                    if 0 <= a < nx and 0 <= b < ny and freeT[l][b, a] and edge_ok[b, a]:
                        cells.add((a, b, l))
        for (a, b, l2) in cells:
            out.setdefault(find(key(l2, labels[l2][b, a])), []).append((a, b, l2))
    return out

print('\n=== per-target reachability (all 138 nets as obstacles) ===', flush=True)
stats = {'same': [], 'diff': [], 'none': []}
for net in targets:
    pads = [p for p in r.nets[net] if p.net == net]
    acc = [pad_access(p) for p in pads]
    rootsets = [set(a.keys()) for a in acc]
    if any(len(s) == 0 for s in rootsets):
        stats['none'].append(net)
        verdict = 'NO_ACCESS'
    else:
        common = set.intersection(*rootsets)
        # chain: pad i connects to pad i+1 if their root sets intersect (same component)
        allsame = bool(common)
        if allsame:
            stats['same'].append(net)
            verdict = 'SAME_COMP'
        else:
            # check pairwise chain
            ok = True
            for i in range(len(pads) - 1):
                if not (rootsets[i] & rootsets[i + 1]):
                    ok = False
                    break
            stats['diff'].append(net)
            verdict = 'CHAIN' if ok else 'SPLIT'
    sizes = []
    for s in rootsets:
        tot = 0
        for root in s:
            # size of the component root: approximate by summing labels mapping to it
            tot += 0
        sizes.append(len(s))
    print('%-34s %-10s roots=%s' % (net, verdict, sizes), flush=True)

print('\nSUMMARY same=%d chain/split=%d no_access=%d' % (len(stats['same']), len(stats['diff']), len(stats['none'])))
print('SAME:', ','.join(stats['same']))
print('NO_ACCESS:', ','.join(stats['none']))
