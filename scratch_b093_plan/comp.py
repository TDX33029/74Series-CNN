import json, sys, time, math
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
nx, ny, NL, N = r.nx, r.ny, r.NL, r.N

occT = np.stack([r.occ_track[l].reshape(ny, nx) for l in range(NL)])
occV = np.stack([r.occ_via[l].reshape(ny, nx) for l in range(NL)])
padT = np.stack([r.pad_count_track[l].reshape(ny, nx) for l in range(NL)])
padV = np.stack([r.pad_count_via[l].reshape(ny, nx) for l in range(NL)])

def own_arrays(net):
    own_t = [set() for _ in range(NL)]
    own_v = [set() for _ in range(NL)]
    for p in r.nets.get(net, []):
        for l in p.layers:
            c = r._pad_cells(p, m.PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
                for yy, xx in zip(ys, xs):
                    own_t[l].add((iy0+yy)*nx + (ix0+xx))
            c = r._pad_cells(p, m.VIA_PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ys, xs = np.nonzero(D < m.VIA_PAD_MARGIN + 2.0)
                for yy, xx in zip(ys, xs):
                    own_v[l].add((iy0+yy)*nx + (ix0+xx))
    return own_t, own_v

def masks(net):
    val = r.net_val[net]
    own_t, own_v = own_arrays(net)
    freeT = np.zeros((NL, ny, nx), bool)
    freeV = np.zeros((NL, ny, nx), bool)
    for l in range(NL):
        cnt = padT[l]
        ownmask = np.zeros((ny, nx), bool)
        for idx in own_t[l]:
            ownmask[idx // nx, idx % nx] = True
        blk = (cnt != 0) & ~(ownmask & (cnt == 1))
        v = occT[l]
        blk |= (v != 0) & (v != val)
        freeT[l] = ~blk
        cntv = padV[l]
        ownvmask = np.zeros((ny, nx), bool)
        for idx in own_v[l]:
            ownvmask[idx // nx, idx % nx] = True
        blkv = (cntv != 0) & ~ownvmask
        vv = occV[l]
        blkv |= (vv != 0) & (vv != val)
        freeV[l] = ~blkv
    return freeT, freeV

def component(net, sx, sy, sl):
    freeT, freeV = masks(net)
    cur = np.zeros((NL, ny, nx), bool)
    if freeT[sl, sy, sx]:
        cur[sl, sy, sx] = True
    else:
        return cur, 'start_blocked'
    for it in range(20000):
        nxt = cur.copy()
        nxt[:, 1:, 1:] |= cur[:, :-1, :-1]
        nxt[:, :-1, :-1] |= cur[:, 1:, 1:]
        nxt[:, 1:, :-1] |= cur[:, :-1, 1:]
        nxt[:, :-1, 1:] |= cur[:, 1:, :-1]
        nxt[:, :, 1:] |= cur[:, :, :-1]
        nxt[:, :, :-1] |= cur[:, :, 1:]
        nxt[:, 1:, :] |= cur[:, :-1, :]
        nxt[:, :-1, :] |= cur[:, 1:, :]
        nxt &= freeT
        anyl = nxt.any(axis=0)
        vt = freeV & anyl[None, :, :]
        nxt |= vt
        nxt &= freeT
        if (nxt == cur).all():
            return cur, 'fp_%d' % it
        cur = nxt
    return cur, 'maxiter'

nets = sys.argv[1].split(',')
for net in nets:
    pads = r.nets[net]
    sp = pads[0]
    sl = sp.layers[0]
    print('==', net, 'start', sp.des, sp.pin, sp.ix, sp.iy, 'l', sl, 'freeT at pad?', masks(net)[0][sl, sp.iy, sp.ix])
    t0 = time.time()
    comp, why = component(net, sp.ix, sp.iy, sl)
    print('   component cells', comp.sum(), why, '%.1fs' % (time.time()-t0))
    for p in pads:
        hits = [(l, bool(comp[l, p.iy, p.ix])) for l in p.layers]
        print('   pad', p.des, p.pin, hits)
