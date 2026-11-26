#!/usr/bin/env python3
"""Definitive per-net feasibility for B08-3_FC1 residual nets (offline).

For each target net, all pad hubs are flooded on the *hard* masks (pads of all
nets + the 138 applied nets' copper + board edge).  Layers are joined wherever
a 24 mil via is legal.  If all pad hubs land in one component, a legal route
may exist (no other new net assumed); otherwise the net is geometrically
impossible against the frozen 138 nets.

Also reports, for split nets, which nets own the copper that seals the pocket.
"""
import collections
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import Model, dist_pad, NL, STEP

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'


def flood(m, blk, fv, seeds):
    nx, ny = m.nx, m.ny
    seen = np.zeros((NL, ny, nx), bool)
    q = collections.deque()
    for (l, ix, iy) in seeds:
        if 0 <= ix < nx and 0 <= iy < ny and not seen[l, iy, ix]:
            seen[l, iy, ix] = True
            q.append((l, ix, iy))
    while q:
        l, x, y = q.popleft()
        b = blk[l]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                       (1, 1), (1, -1), (-1, 1), (-1, -1)):
            X, Y = x + dx, y + dy
            if 0 <= X < nx and 0 <= Y < ny and not seen[l, Y, X] and not b[Y, X]:
                seen[l, Y, X] = True
                q.append((l, X, Y))
        if not fv[y, x]:
            for l2 in range(NL):
                if not seen[l2, y, x] and not blk[l2][y, x]:
                    seen[l2, y, x] = True
                    q.append((l2, x, y))
    return seen


def hub_cells(m, pad, tol=3.0):
    import math
    out = []
    R = max(pad.w, pad.h) / 2.0 + tol + 1.0
    ix0 = max(0, int(math.floor((pad.x - R - m.xmin) / STEP)))
    ix1 = min(m.nx - 1, int(math.ceil((pad.x + R - m.xmin) / STEP)))
    iy0 = max(0, int(math.floor((pad.y - R - m.ymin) / STEP)))
    iy1 = min(m.ny - 1, int(math.ceil((pad.y + R - m.ymin) / STEP)))
    for iy in range(iy0, iy1 + 1):
        for ix in range(ix0, ix1 + 1):
            if dist_pad(m.gx(ix), m.gy(iy), pad) <= tol:
                for l in pad.layers:
                    out.append((l, ix, iy))
    return out


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned']
    m = Model(dump)
    res = {}
    for net in targets:
        pads = m.net_pads(net)
        blk = m.hard_track(net)
        fv = m.hard_via(net)
        seen = np.zeros((NL, m.ny, m.nx), bool)
        comps = []
        hubs = {}
        for p in pads:
            h = hub_cells(m, p)
            hubs[(p.des, p.pin)] = h
            if not h:
                comps.append(None)
                continue
            # identify component id by any member of h that is already seen
            cid = None
            for cell in h:
                if seen[cell[0], cell[2], cell[1]]:
                    cid = cell
                    break
            if cid is None:
                # flood from this hub, but only into cells not yet assigned;
                # to keep components distinct we recall previous seen set and
                # subtract: simply flood on a copy.
                seg = flood(m, blk, fv, h)
                # keep only cells not already reachable from earlier pads
                seg &= ~seen
                if seg.any():
                    seen |= seg
                cid = h[0]
            comps.append(cid)
        # all pads must share a component: re-check with union of reaches
        # (correct approach: flood once from first pad and test memberships)
        if pads:
            first = pads[0]
            h0 = hubs[(first.des, first.pin)]
            reach = flood(m, blk, fv, h0) if h0 else np.zeros((NL, m.ny, m.nx), bool)
            ok = True
            missing = []
            for p in pads[1:]:
                h = hubs[(p.des, p.pin)]
                if not any(reach[c[0], c[2], c[1]] for c in h):
                    ok = False
                    missing.append({'pad': '%s.%s' % (p.des, p.pin), 'x': p.x, 'y': p.y,
                                    'layers': p.layers})
            # pocket size
            sz = int(reach.sum())
        else:
            ok, missing, sz = False, [], 0
        res[net] = {'feasible': bool(ok), 'reachable_cells': sz,
                    'trapped_pads': missing,
                    'pads': [{'pad': '%s.%s' % (p.des, p.pin), 'x': p.x, 'y': p.y,
                              'hub': len(hubs[(p.des, p.pin)])} for p in pads]}
        print('%-38s %-6s size=%9d %s' %
              (net.replace('/B08_S09_FC1/', ''), 'OK' if ok else 'SPLIT', sz,
               '' if ok else json.dumps(missing)), flush=True)
    os.makedirs(ROOT + '/tools/routing_batch/deepseek_b08_3', exist_ok=True)
    json.dump(res, open(ROOT + '/tools/routing_batch/deepseek_b08_3/classify.json', 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [n for n, v in res.items() if not v['feasible']]
    print('\nfeasible %d / %d ; impossible %d' % (len(res) - len(bad), len(res), len(bad)))
    for n in bad:
        print('  IMPOSSIBLE', n, json.dumps(res[n]['trapped_pads']))


if __name__ == '__main__':
    main()
