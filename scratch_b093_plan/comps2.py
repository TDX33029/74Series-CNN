import json, sys, time, math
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

# static arrays
occT = np.stack([r.occ_track[l].reshape(ny, nx) for l in range(NL)])
occV = np.stack([r.occ_via[l].reshape(ny, nx) for l in range(NL)])
padT = np.stack([r.pad_count_track[l].reshape(ny, nx) for l in range(NL)])
padV = np.stack([r.pad_count_via[l].reshape(ny, nx) for l in range(NL)])
# zero-margin masks for pads that commit nothing to occupancy but still block
base_freeT = (padT == 0) & (occT == 0)
via_allowed = np.ones((ny, nx), bool)
for l in range(NL):
    via_allowed &= (padV[l] == 0) & (occV[l] == 0)
ix_lo = int(math.ceil(m.EDGE_TRACK / m.STEP)); ix_hi = nx - 1 - ix_lo
iy_lo = int(math.ceil(m.EDGE_TRACK / m.STEP)); iy_hi = ny - 1 - iy_lo
edge_ok = np.zeros((ny, nx), bool)
edge_ok[iy_lo:iy_hi+1, ix_lo:ix_hi+1] = True
# A* also blocks steps taken FROM an edge zone, so all interior cells are what matter
print('edge_ok cells', edge_ok.sum())

def own_masks(net):
    val = r.net_val[net]
    ownT = np.zeros((NL, ny, nx), bool)
    ownV = np.zeros((NL, ny, nx), bool)
    for p in r.nets.get(net, []):
        for l in p.layers:
            c = r._pad_cells(p, m.PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
                ownT[l, iy0+ys, ix0+xs] = True
            c = r._pad_cells(p, m.VIA_PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ys, xs = np.nonzero(D < m.VIA_PAD_MARGIN + 2.0)
                ownV[l, iy0+ys, ix0+xs] = True
    return val, ownT, ownV

def net_free(net):
    val, ownT, ownV = own_masks(net)
    freeT = np.zeros((NL, ny, nx), bool)
    for l in range(NL):
        cnt = padT[l]
        ok = (cnt == 0) | (ownT[l] & (cnt == 1))
        v = occT[l]
        ok &= (v == 0) | (v == val)
        freeT[l] = ok
    via = np.broadcast_to(via_allowed[None, :, :], (NL, ny, nx)).copy()
    return freeT, via

class DSU:
    def __init__(self, n):
        self.p = np.arange(n)
    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra

def analyze(net):
    freeT, via = net_free(net)
    labels = []
    off = 0
    offsets = []
    for l in range(NL):
        lab, n = ndimage.label(freeT[l] & edge_ok, structure=np.ones((3, 3), int))
        labels.append(lab)
        offsets.append(off)
        off += int(lab.max()) + 1
    dsu = DSU(off)
    ys, xs = np.nonzero(via_allowed & edge_ok)
    for y, x in zip(ys, xs):
        base = None
        for l in range(NL):
            lb = labels[l][y, x]
            if lb == 0:
                continue
            k = offsets[l] + lb
            if base is None:
                base = k
            else:
                dsu.union(base, k)
    def roots_at(p):
        s = set()
        val, ownT, ownV = own_masks(net)
        for l in p.layers:
            c = r._pad_cells(p, m.PAD_MARGIN)
            if not c:
                continue
            ix0, ix1, iy0, iy1, D = c
            ys2, xs2 = np.nonzero(D < m.PAD_MARGIN + 2.0)
            for yy, xx in zip(ys2, xs2):
                X, Y = ix0+xx, iy0+yy
                if not edge_ok[Y, X]:
                    continue
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        a, b = X+dx, Y+dy
                        if 0 <= a < nx and 0 <= b < ny and freeT[l][b, a] and edge_ok[b, a]:
                            lb = labels[l][b, a]
                            if lb:
                                s.add(dsu.find(offsets[l] + lb))
        return s
    pads = [p for p in r.nets.get(net, []) if p.net == net]
    rs = [roots_at(p) for p in pads]
    return pads, rs, freeT, labels, dsu, offsets

nets = sys.argv[1].split(',') if len(sys.argv) > 1 else targets
out = {}
for net in nets:
    t0 = time.time()
    pads, rs, freeT, labels, dsu, offsets = analyze(net)
    inter = set.intersection(*rs) if rs else set()
    verdict = 'SAME' if inter else 'SPLIT'
    out[net] = (verdict, [len(s) for s in rs])
    print('%-34s %-6s roots=%s  %.1fs' % (net, verdict, [len(s) for s in rs], time.time()-t0), flush=True)
if len(nets) > 10:
    same = [k for k, v in out.items() if v[0] == 'SAME']
    print('\nSAME %d / %d' % (len(same), len(out)))
    print('SPLIT:', ','.join(k for k, v in out.items() if v[0] == 'SPLIT'))
