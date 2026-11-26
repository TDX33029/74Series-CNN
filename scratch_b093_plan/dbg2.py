import json, sys, time
import numpy as np
from scipy import ndimage
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(BOARD, encoding='utf-8'))
b = ds_router.Board(dump, step=5.0)
net = '/B09_S09_FC2/FC_A_LAT4'
r = ds_router.NetRouter(b, net)
pads = b.by_net[net]
p0, p1 = pads
N, nx, ny = b.N, b.nx, b.ny

tree = np.zeros((ds_router.NL, ny, nx), bool)
for l in p0.layers:
    c = b.field(p0, ds_router.PAD_M)
    if c:
        ix0, ix1, iy0, iy1, D = c
        tree[l, iy0:iy1+1, ix0:ix1+1] |= (D < ds_router.PAD_M)
tree &= r.free_np
print('tree cells', tree.sum(), 'per layer', [int(tree[l].sum()) for l in range(6)])

starts = r.own_cells(p1)
print('start cells', len(starts), 'per layer', [sum(1 for s in starts if s // N == l) for l in range(6)])
freeflat = np.frombuffer(r.free, dtype=np.uint8).reshape(ds_router.NL, ny, nx)
print('free per layer', [int(freeflat[l].sum()) for l in range(6)])

# are start cells in same component as tree?
lab = []
for l in range(6):
    L, n = ndimage.label(r.free_np[l], structure=np.ones((3,3), int))
    lab.append(L)
tree_labels = set()
for l in range(6):
    ys, xs = np.nonzero(tree[l])
    for y, x in zip(ys[:200], xs[:200]):
        if lab[l][y, x]:
            tree_labels.add((l, lab[l][y, x]))
print('tree labels sample', list(tree_labels)[:10])
start_labels = set()
for s in starts:
    l, idx = divmod(s, N)
    y, x = divmod(idx, nx)
    if lab[l][y, x]:
        start_labels.add((l, lab[l][y, x]))
print('start labels', list(start_labels)[:20])
print('overlap', tree_labels & start_labels)

# via connectivity: can we move from a start label to a tree label via vias?
# print the specific layers
for (l, lb) in sorted(start_labels):
    sz = int((lab[l] == lb).sum())
    print('  start label layer %d lb %d size %d' % (l, lb, sz))
for (l, lb) in sorted(tree_labels):
    sz = int((lab[l] == lb).sum())
    print('  tree label layer %d lb %d size %d' % (l, lb, sz))
