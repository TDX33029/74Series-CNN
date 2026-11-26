#!/usr/bin/env python3
"""Bounded escape diagnosis: for each residual pad, flood free space and report
which foreign nets wall the pocket.

Pure offline. Grid = manual_router2 (5 mil, 6 layers). Copper of all nets NOT in
the target set is an obstacle (same policy as route_targeted.py).

Usage:
  python -I tools/routing_batch/_b092/diag_escape.py <board.json> <needs.json> <out.json> [--box 400]
"""
import json
import math
import sys
from collections import deque, Counter

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m

LAYERS = [1, 2, 15, 16, 17, 18]


def build_seed(dump, targets):
    nets = {}
    copper = dump.get('copper') or {}

    def ent(net):
        return nets.setdefault(net, {"net": net, "lines": [], "vias": []})

    for ln in copper.get('lines') or []:
        net = (ln.get('net') or '').strip()
        if not net or net in targets or ln.get('layer') not in LAYERS:
            continue
        ent(net)["lines"].append({"Layer": LAYERS.index(ln['layer']),
                                  "X1": ln['startX'], "Y1": ln['startY'],
                                  "X2": ln['endX'], "Y2": ln['endY']})
    for v in copper.get('vias') or []:
        net = (v.get('net') or '').strip()
        if not net or net in targets:
            continue
        ent(net)["vias"].append([v['x'], v['y']])
    return [e for e in nets.values() if e['lines'] or e['vias']]


def flood_pad(r, pad, box, maxd):
    """BFS bounded in a box around pad; returns (free_cells dict, boundary_counter)."""
    nx, ny, NL = r.nx, r.ny, r.NL
    ix0 = max(0, int((pad.x - box - r.xmin) // m.STEP))
    ix1 = min(nx - 1, int((pad.x + box - r.xmin) // m.STEP))
    iy0 = max(0, int((pad.y - box - r.ymin) // m.STEP))
    iy1 = min(ny - 1, int((pad.y + box - r.ymin) // m.STEP))
    own_t, own_v = r.own_sets(pad.net)
    seen = bytearray((ix1 - ix0 + 1) * (iy1 - iy0 + 1) * NL)
    W = ix1 - ix0 + 1
    H = iy1 - iy0 + 1

    def sidx(ix, iy, l):
        return ((iy - iy0) * W + (ix - ix0)) * NL + l

    dq = deque()
    # seed own pad cells
    for l in pad.layers:
        c = r._pad_cells(pad, m.PAD_MARGIN)
        if not c:
            continue
        a0, a1, b0, b1, D = c
        ys, xs = (D < m.PAD_MARGIN + 2.0).nonzero()
        for yy, xx in zip(ys.tolist(), xs.tolist()):
            ix, iy = a0 + xx, b0 + yy
            oidx = iy * nx + ix
            if oidx not in own_t[l]:
                continue
            if ix < ix0 or ix > ix1 or iy < iy0 or iy > iy1:
                continue
            s = sidx(ix, iy, l)
            if not seen[s]:
                seen[s] = 1
                dq.append((ix, iy, l))
    if not dq:
        # pad centre fallback on its own layers
        ix, iy = pad.ix, pad.iy
        for l in pad.layers:
            s = sidx(ix, iy, l)
            seen[s] = 1
            dq.append((ix, iy, l))

    val2net = {v: n for n, v in r.net_val.items()}
    boundary = Counter()
    best = 0.0
    reached = 0
    while dq:
        ix, iy, l = dq.popleft()
        reached += 1
        d = math.hypot(r.gx(ix) - pad.x, r.gy(iy) - pad.y)
        if d > best:
            best = d
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nxi, nyi = ix + dx, iy + dy
            if nxi < ix0 or nxi > ix1 or nyi < iy0 or nyi > iy1:
                continue
            nidx = nyi * nx + nxi
            cnt = r.pad_count_track[l][nidx]
            if cnt and not (nidx in own_t[l] and cnt == 1):
                boundary['PAD:' + ','.join(sorted({p.net for p in r.pads if p.ix == nxi and p.iy == nyi and l in p.layers and p.net != pad.net}))] += 1
                continue
            o = r.occ_track[l][nidx]
            if o:
                boundary['NET:' + val2net.get(int(o), '?')] += 1
                continue
            s = sidx(nxi, nyi, l)
            if seen[s]:
                continue
            seen[s] = 1
            dq.append((nxi, nyi, l))
        # layer change (optimistic: ignore via legality, just flags sealing at 2D)
        for l2 in range(NL):
            s = sidx(ix, iy, l2)
            if seen[s]:
                continue
            vpad = r.pad_count_via[l2][ix + iy * nx]
            if vpad:
                continue
            seen[s] = 1
            dq.append((ix, iy, l2))
    return best, reached, boundary


def main():
    board, needs, out = sys.argv[1], sys.argv[2], sys.argv[3]
    box = 400.0
    for a in sys.argv[4:]:
        if a.startswith('--box'):
            box = float(a.split('=')[1])
    dump = json.load(open(board, encoding='utf-8'))
    targets = [n for n in json.load(open(needs, encoding='utf-8')) if n]
    tset = set(targets)
    seed = build_seed(dump, tset)
    r = m.Router(dump)
    r.seed_plan(seed)
    print('grid %dx%d pads=%d seed_objects=%d targets=%d box=%.0f' % (
        r.nx, r.ny, len(r.pads), len(seed), len(targets), box), flush=True)

    report = {}
    blockers = Counter()
    sealed_pads = []
    for net in targets:
        pads = [p for p in r.nets.get(net, []) if p.net == net]
        rows = []
        for p in pads:
            reach, cells, bnd = flood_pad(r, p, box, box)
            sealed = reach < 120.0
            rows.append({'des': p.des, 'pin': p.pin, 'x': p.x, 'y': p.y,
                         'reach': round(reach, 1), 'cells': cells, 'sealed': sealed,
                         'boundary': dict(bnd.most_common(8))})
            if sealed:
                sealed_pads.append((net, p.des, p.pin, p.x, p.y, round(reach, 1)))
                for k, c in bnd.items():
                    if k.startswith('NET:'):
                        blockers[k[4:]] += c
        report[net] = rows
        print('%-42s %s' % (net.split('/')[-1], ' '.join(
            '%s.%s:%s%.0f' % (x['des'], x['pin'], 'SEALED@' if x['sealed'] else '', x['reach'])
            for x in rows)), flush=True)
    json.dump(report, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\nsealed pads: %d / %d' % (len(sealed_pads), sum(len(v) for v in report.values())))
    for s in sealed_pads:
        print('  SEALED %-40s %s.%s (%.0f,%.0f) reach=%.0f' % (s[0].split('/')[-1], s[1], s[2], s[3], s[4], s[5]))
    print('\ntop blocker nets (adjacent copper cell count):')
    for n, c in blockers.most_common(40):
        print('  %-42s %d' % (n.split('/')[-1], c))


if __name__ == '__main__':
    main()
