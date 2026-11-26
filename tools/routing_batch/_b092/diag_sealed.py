#!/usr/bin/env python3
"""Diagnose pad sealing for residual nets against already-applied copper.

Pure offline. Reuses manual_router2 masks (5 mil grid, 6 layers) and seeds the
existing copper of non-target nets as protected obstacle exactly like
route_targeted.py. For every pad of every target net, flood-fill from the pad's
own mask cells and report:
  * whether the pad can escape (reach a cell > ESCAPE_R mil from pad centre)
  * the set of foreign nets whose copper/pads touch the local neighbourhood

Usage: python -I tools/routing_batch/_b092/diag_sealed.py <board.json> <needs.json> <out.json>
"""
import json
import sys
import math
from collections import deque, Counter

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m


def build_seed(dump, targets):
    nets = {}
    copper = dump.get('copper') or {}

    def ent(net):
        return nets.setdefault(net, {"net": net, "lines": [], "vias": []})

    for ln in copper.get('lines') or []:
        net = (ln.get('net') or '').strip()
        if not net or net in targets:
            continue
        if ln.get('layer') not in [1, 2, 15, 16, 17, 18]:
            continue
        ent(net)["lines"].append({"Layer": [1, 2, 15, 16, 17, 18].index(ln['layer']),
                                  "X1": ln['startX'], "Y1": ln['startY'],
                                  "X2": ln['endX'], "Y2": ln['endY']})
    for v in copper.get('vias') or []:
        net = (v.get('net') or '').strip()
        if not net or net in targets:
            continue
        ent(net)["vias"].append([v['x'], v['y']])
    return [e for e in nets.values() if e['lines'] or e['vias']]


ESCAPE_R = 120.0  # mil from pad centre considered "escaped"


def flood(r, pad, own_t):
    """Flood the free/own cells reachable from pad's mask cells."""
    nx, ny, NL = r.nx, r.ny, r.NL
    layers = list(pad.layers)
    seen = set()
    dq = deque()
    # seed: cells in own pad track mask on its layers
    for l in layers:
        c = r._pad_cells(pad, m.PAD_MARGIN)
        if not c:
            continue
        ix0, ix1, iy0, iy1, D = c
        ys, xs = (D < m.PAD_MARGIN + 2.0).nonzero()
        for yy, xx in zip(ys.tolist(), xs.tolist()):
            idx = (iy0 + yy) * nx + (ix0 + xx)
            if idx in own_t[l]:
                node = (idx, l)
                if node not in seen:
                    seen.add(node)
                    dq.append(node)
    if not dq:
        # fall back: pad centre cell
        for l in layers:
            dq.append((pad.iy * nx + pad.ix, l))
            seen.add((pad.iy * nx + pad.ix, l))

    while dq:
        idx, l = dq.popleft()
        iy, ix = divmod(idx, nx)
        # neighbours
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nxi, nyi = ix + dx, iy + dy
            if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= ny:
                continue
            nidx = nyi * nx + nxi
            node = (nidx, l)
            if node in seen:
                continue
            cnt = r.pad_count_track[l][nidx]
            if cnt:
                if not (nidx in own_t[l] and cnt == 1):
                    continue
            v = r.occ_track[l][nidx]
            if v != 0:
                continue
            seen.add(node)
            dq.append(node)
        # vias (layer change) only where via legal
        cidx = idx
        ok = True
        for ll in range(NL):
            if r.pad_count_via[ll][cidx]:
                ok = False
                break
            vv = r.occ_via[ll][cidx]
            if vv != 0:
                ok = False
                break
        if ok:
            for l2 in range(NL):
                node = (cidx, l2)
                if node not in seen:
                    seen.add(node)
                    dq.append(node)
    # escaped?
    best = 0.0
    for idx, l in seen:
        iy, ix = divmod(idx, nx)
        d = math.hypot(r.gx(ix) - pad.x, r.gy(iy) - pad.y)
        if d > best:
            best = d
    return best, len(seen)


def main():
    board, needs, out = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(board, encoding='utf-8'))
    targets = [n for n in json.load(open(needs, encoding='utf-8')) if n]
    tset = set(targets)
    seed = build_seed(dump, tset)
    r = m.Router(dump)
    r.seed_plan(seed)
    print('grid %dx%d pads=%d seed_objects=%d targets=%d' % (r.nx, r.ny, len(r.pads), len(seed), len(targets)))

    report = {}
    for net in targets:
        pads = [p for p in r.nets.get(net, []) if p.net == net]
        own_t, own_v = r.own_sets(net)
        rows = []
        for p in pads:
            reach, cells = flood(r, p, own_t)
            rows.append({'des': p.des, 'pin': p.pin, 'x': p.x, 'y': p.y,
                         'layers': p.layers, 'reach': round(reach, 1), 'cells': cells,
                         'sealed': reach < ESCAPE_R})
        report[net] = rows
        tag = 'SEALED' if any(x['sealed'] for x in rows) else 'ok'
        print('%-42s %-6s %s' % (net, tag, ', '.join('%s.%s reach=%.0f' % (x['des'], x['pin'], x['reach']) for x in rows)))
    json.dump(report, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sealed = [n for n, rows in report.items() if any(x['sealed'] for x in rows)]
    print('nets with >=1 sealed pad: %d / %d' % (len(sealed), len(targets)))
    print('SEALED:', ','.join(sealed))


if __name__ == '__main__':
    main()
