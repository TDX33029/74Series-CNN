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
n = r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL, N = r.nx, r.ny, r.NL, r.N
print('seeded', n, 'grid %dx%d' % (nx, ny))

occT = np.stack([r.occ_track[l].reshape(ny, nx) for l in range(NL)])
occV = np.stack([r.occ_via[l].reshape(ny, nx) for l in range(NL)])
padT = np.stack([r.pad_count_track[l].reshape(ny, nx) for l in range(NL)])
padV = np.stack([r.pad_count_via[l].reshape(ny, nx) for l in range(NL)])

def own_cells(net):
    """Boolean (NL,ny,nx) of cells allowed because they belong to this net's pads/copper."""
    own = np.zeros((NL, ny, nx), bool)
    val = r.net_val[net]
    for l in range(NL):
        own[l] |= (occT[l] == val) | (occV[l] == val)
    for p in r.nets.get(net, []):
        for l in p.layers:
            c = r._pad_cells(p, m.PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                own[l][iy0:iy1+1, ix0:ix1+1] |= (D < m.PAD_MARGIN + 2.0)
    return own

def reach(net, start_xy=None, max_iter=6000):
    own = own_cells(net)
    free = (~((padT != 0) | (occT != 0)) | own)
    viafree = (~((padV != 0) | (occV != 0)) | own)
    # 8-neighbour in-layer dilation + via transitions
    def dil(mask):
        out = mask.copy()
        # horizontal/vertical
        out[:, :, 1:] |= mask[:, :, :-1]
        out[:, :, :-1] |= mask[:, :, 1:]
        out[:, 1:, :] |= mask[:, :-1, :]
        out[:, :-1, :] |= mask[:, 1:, :]
        # diagonals
        out[:, 1:, 1:] |= mask[:, :-1, :-1]
        out[:, :-1, :-1] |= mask[:, 1:, 1:]
        out[:, 1:, :-1] |= mask[:, :-1, 1:]
        out[:, :-1, 1:] |= mask[:, 1:, :-1]
        out &= free
        return out
    def viatrans(mask):
        # a position reachable on any layer allows all layers where via is free
        anyl = mask.any(axis=0)
        out = mask | (viafree & anyl[None, :, :])
        return out & free
    startmask = np.zeros((NL, ny, nx), bool)
    if start_xy is None:
        pads = r.nets[net]
        p = pads[0]
        for l in p.layers:
            startmask[l, p.iy, p.ix] = True
    else:
        for l in range(NL):
            startmask[l, start_xy[1], start_xy[0]] = True
    startmask &= free
    if not startmask.any():
        return None, 'start_blocked'
    cur = startmask
    for it in range(max_iter):
        nxt = viatrans(dil(cur))
        if nxt.sum() == cur.sum() and (nxt == cur).all():
            return cur, 'fixedpoint_%d' % it
        cur = nxt
    return cur, 'maxiter'

nets = sys.argv[1].split(',')
for net in nets:
    t0 = time.time()
    region, why = reach(net)
    if region is None:
        print('%-30s %s' % (net, why)); continue
    pads = r.nets[net]
    tot = region.sum()
    print('%-30s %-16s cells=%d (%.1f%% of grid) %.1fs' % (net, why, tot, 100.0*tot/(N*NL), time.time()-t0))
    for p in pads:
        hit = any(region[l, p.iy, p.ix] for l in p.layers)
        # also check neighbours of pad cell
        print('    pad %s.%s reachable=%s' % (p.des, p.pin, hit))
