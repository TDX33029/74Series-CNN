#!/usr/bin/env python3
"""Faithful offline feasibility analysis for B08-3_FC1 residual nets.

Mirrors manual_router2 semantics exactly:
- passable track cell: no pad mask (except own pad where pad_count==1), no
  foreign copper mask, inside edge band.
- layer change only where a via is legal (no pad_mask_via on any layer, no
  foreign via mask on any layer) OR at the centre cell of an own THT pad
  (a plated through hole is itself a layer link for the router start/goal).
- 8-connectivity within a layer, layers joined as above.

Reports per net whether every pad centre is in one component.
No EDA access.
"""
import json
import sys

sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import numpy as np
from scipy import ndimage
import manual_router2 as m
from route_targeted import build_seed

BOARD = 'tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = 'tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
ST = np.ones((3, 3), np.uint8)


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    brief = json.load(open(BRIEF, encoding='utf-8'))
    targets = brief['needs_unplanned']

    r = m.Router(dump)
    seeded = r.seed_plan(build_seed(dump, set(targets)))
    nx, ny, NL = r.nx, r.ny, r.NL
    print('grid %dx%d layers %d seeded %d protected %d' %
          (nx, ny, NL, seeded, len(r.protected)), flush=True)

    xs = r.xmin + np.arange(nx) * m.STEP
    ys = r.ymin + np.arange(ny) * m.STEP
    band = ((ys < r.ymin + m.EDGE_TRACK) | (ys > r.ymax - m.EDGE_TRACK))[:, None] | \
           ((xs < r.xmin + m.EDGE_TRACK) | (xs > r.xmax - m.EDGE_TRACK))[None, :]

    padT = np.zeros((NL, ny, nx), np.int16)
    padV = np.zeros((NL, ny, nx), np.int16)
    occT = np.zeros((NL, ny, nx), np.int16)
    occV = np.zeros((NL, ny, nx), np.int16)
    for l in range(NL):
        padT[l] = r.pad_count_track[l].reshape(ny, nx)
        padV[l] = r.pad_count_via[l].reshape(ny, nx)
        occT[l] = r.occ_track[l].reshape(ny, nx)
        occV[l] = r.occ_via[l].reshape(ny, nx)
    baseFree = np.zeros((NL, ny, nx), bool)
    baseVia = np.zeros((NL, ny, nx), bool)
    for l in range(NL):
        baseFree[l] = (padT[l] == 0) & (occT[l] == 0) & ~band
        baseVia[l] = (padV[l] == 0) & (occV[l] == 0) & ~band

    results = []
    for net in targets:
        pads = [p for p in r.nets.get(net, []) if p.net == net]
        if len(pads) < 2:
            results.append({'net': net, 'verdict': 'single_pad', 'pads': []})
            continue
        own_t, own_v = r.own_sets(net)
        val = r.net_val[net]
        ownT = np.zeros((NL, ny, nx), bool)
        for l in range(NL):
            if own_t[l]:
                a = np.fromiter(own_t[l], np.int64, len(own_t[l]))
                ownT[l].reshape(-1)[a] = True
        # passable: free, or own pad where it is the only pad mask, or own copper
        pass2 = baseFree.copy()
        for l in range(NL):
            pass2[l] |= ownT[l] & (padT[l] == 1)
            pass2[l] |= (occT[l] == val)
        # via link cells: true for all layers
        link = np.ones((ny, nx), bool)
        for l in range(NL):
            link &= (baseVia[l] | (own_v[l] and False))  # own pads block vias in router
        # through-hole own pad centres also link layers
        for p in pads:
            if len(p.layers) == NL:
                link[p.iy, p.ix] = True

        counts = []
        labels = np.zeros((NL, ny, nx), np.int32)
        for l in range(NL):
            lab, n = ndimage.label(pass2[l], structure=ST)
            labels[l] = lab
            counts.append(n)
        offs = [0]
        for c in counts:
            offs.append(offs[-1] + c)
        parent = list(range(offs[-1] + 1))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        ys_i, xs_i = np.nonzero(link)
        for y, x in zip(ys_i, xs_i):
            base = None
            ok = True
            for l in range(NL):
                lb = int(labels[l, y, x])
                if lb == 0:
                    ok = False
                    break
                gid = offs[l] + lb
                if base is None:
                    base = gid
                else:
                    union(base, gid)
        padinfo = []
        comps = []
        for p in pads:
            s = set()
            reasons = []
            for l in p.layers:
                lb = int(labels[l, p.iy, p.ix])
                reasons.append((l, lb))
                if lb:
                    s.add(find(offs[l] + lb))
            comps.append(s)
            padinfo.append({'des': p.des, 'pin': p.pin, 'x': p.x, 'y': p.y,
                            'layers': p.layers, 'cells': reasons})
        common = set.intersection(*comps) if comps else set()
        verdict = 'CONNECTED' if common else 'SPLIT'
        # component sizes for diagnosis
        sizes = []
        for p, s in zip(pads, comps):
            for g in s:
                sizes.append(g)
        results.append({'net': net, 'verdict': verdict, 'pads': padinfo,
                        'comps': [sorted(c) for c in comps]})
        print('%-38s %-9s padcomps=%s' % (net, verdict, [sorted(c) for c in comps]),
              flush=True)

    conn = [x for x in results if x['verdict'] == 'CONNECTED']
    split = [x for x in results if x['verdict'] == 'SPLIT']
    print('\nCONNECTED %d / SPLIT %d' % (len(conn), len(split)))
    print('SPLIT:', ', '.join(x['net'] for x in split))
    json.dump(results,
              open('tools/routing_batch/deepseek_b08_3/feasibility.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
