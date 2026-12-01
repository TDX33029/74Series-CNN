#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 B1 失败 SMD 网补 via：底部短桩 + 内层走线。"""
import json, math, sys, heapq
from collections import defaultdict

sys.path.insert(0, 'reconcile')
from b1_grid_route import (STEP, NX, NY, LAYERS, inside, pad_allow_indices, astar,
                           simplify, mst_edges, raster_line, raster_pad, TRACK_INFLATE)
from check_plan_clearance import pad_signed_dist

BOARD_W, BOARD_H = 3937.008, 3228.3465
VIA_R = 12.0
VIA_CLEAR = 5.98 + VIA_R
TRACK_HALF = 3.0


def seg_dist_point(a, b, p):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 <= 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def find_via(pad, pads, plans, vias, netpads):
    x0, y0 = pad['x'], pad['y']
    cands = []
    for r in (30, 34, 38, 42, 46, 50):
        for k in range(16):
            a = math.radians(k * 22.5)
            x, y = x0 + r * math.cos(a), y0 + r * math.sin(a)
            if x < 30 or y < 30 or x > BOARD_W - 30 or y > BOARD_H - 30:
                continue
            ok = True
            for q in pads:
                if q is pad:
                    continue
                if q.get('layer') not in (2, 12):
                    continue
                d = pad_signed_dist(x, y, q)
                if d < VIA_CLEAR:
                    ok = False
                    break
            if not ok:
                continue
            for ln in plans:
                if ln['layer'] != 1:
                    continue
                d = seg_dist_point((ln['x1'], ln['y1']), (ln['x2'], ln['y2']), (x, y))
                if d < VIA_R + TRACK_HALF + 4.02:
                    ok = False
                    break
            if not ok:
                continue
            for v in vias:
                if math.hypot(x - v[0], y - v[1]) < 2 * VIA_R + 5.98:
                    ok = False
                    break
            if ok:
                cands.append((r, abs(math.degrees(a) % 90 - 45), x, y))
    if not cands:
        return None
    cands.sort(key=lambda t: (t[0], t[1]))
    return (round(cands[0][2], 3), round(cands[0][3], 3))


def main():
    dump = json.load(open('.work/auth/b1_clean.json', encoding='utf-8'))
    plan = []
    failed = set()
    allpads = []
    nets = defaultdict(list)
    for c in dump['components']:
        for p in c['pads']:
            p = dict(p); p['ref'] = c['designator']; p['pad'] = p.get('pad') or p.get('padNumber')
            allpads.append(p)
            if p.get('net'):
                nets[p['net']].append(p)
    plans = []
    for e in plan:
        for s in e.get('lines', []):
            plans.append({'net': e['net'], 'layer': s['Layer'],
                          'x1': s['X1'], 'y1': s['Y1'], 'x2': s['X2'], 'y2': s['Y2']})
    vias = []
    for e in plan:
        for v in e.get('vias', []):
            vias.append([float(v[0]), float(v[1])])

    # 栅格占用
    pad_block = {L: [[False] * NX for _ in range(NY)] for L in LAYERS}
    import numpy as np
    pad_block = {L: np.zeros((NY, NX), dtype=bool) for L in LAYERS}
    track_block = {L: np.zeros((NY, NX), dtype=bool) for L in LAYERS}
    for p in allpads:
        ls = LAYERS if p.get('layer') == 12 else ([p['layer']] if p.get('layer') in LAYERS else [])
        if ls:
            raster_pad(pad_block, p, ls, 11.0)
    for L in LAYERS:
        pad_block[L][0:3, :] = True; pad_block[L][-3:, :] = True
        pad_block[L][:, 0:3] = True; pad_block[L][:, -3:] = True
    for ln in plans:
        raster_line(track_block, LAYERS[ln['layer']], ln['x1'], ln['y1'], ln['x2'], ln['y2'], TRACK_INFLATE)

    failed = {n for n, pins in nets.items()
              if n and n not in ('GND', '+5V', '+VLED') and not n.startswith('UNCONNECTED') and len(pins) >= 2}

    out = []
    still = []
    order = sorted(failed, key=lambda n: -sum(math.hypot(a['x'] - b['x'], a['y'] - b['y'])
                                               for a, b in mst_edges(nets[n])))
    for net in order:
        pins = nets.get(net) or []
        if len(pins) < 2:
            print('SKIP-pins', net); still.append(net); continue
        # 每个 SMD pin 配 via
        anchors = []
        vmap = {}
        for p in pins:
            if p.get('layer') == 12:
                anchors.append((int(round(p['x'] / STEP)), int(round(p['y'] / STEP))))
            else:
                v = find_via(p, allpads, plans, vias, pins)
                if not v:
                    anchors.append(None); vmap[id(p)] = None
                else:
                    vmap[id(p)] = v
                    anchors.append((int(round(v[0] / STEP)), int(round(v[1] / STEP))))
        if any(a is None for a in anchors):
            print('SKIP-via', net, [(p['ref'], p['padNumber'], p['x'], p['y']) for p in pins if vmap.get(id(p)) is None and p.get('layer') != 12])
            still.append(net); continue
        # 选内层
        best = None
        last_err = None
        for L in (1, 15, 16, 17, 18, 2):
            allow = set()
            for p in pins:
                if p.get('layer') == 12:
                    allow |= pad_allow_indices(p, 11.0)
                else:
                    v = vmap[id(p)]
                    # via 附近允许一个小圆
                    for iy in range(max(0, int((v[1] - 14) // STEP)), int((v[1] + 14) // STEP) + 1):
                        for ix in range(max(0, int((v[0] - 14) // STEP)), int((v[0] + 14) // STEP) + 1):
                            allow.add((ix, iy))
            idx = {id(p): i for i, p in enumerate(pins)}
            edges = mst_edges(pins)
            lines = []
            ok = True
            for A, B in edges:
                sa = anchors[idx[id(A)]]; sb = anchors[idx[id(B)]]
                path = astar(L, sa, sb, pad_block, track_block, allow)
                if path is None:
                    last_err = (L, A.get('ref'), A.get('padNumber'), B.get('ref'), B.get('padNumber'))
                    ok = False; break
                path = simplify(path, L, lambda ix, iy, L=L: bool(pad_block[L][iy, ix] or track_block[L][iy, ix]), allow)
                # 起点/终点接真实引脚或 via
                pa = (A['x'], A['y']) if A.get('layer') == 12 else vmap[id(A)]
                pb = (B['x'], B['y']) if B.get('layer') == 12 else vmap[id(B)]
                pts = [pa] + [(ix * STEP, iy * STEP) for ix, iy in path] + [pb]
                clean = [pts[0]]
                for q in pts[1:]:
                    if math.hypot(q[0] - clean[-1][0], q[1] - clean[-1][1]) < 1e-6:
                        continue
                    clean.append(q)
                for k in range(len(clean) - 1):
                    x1, y1 = clean[k]; x2, y2 = clean[k + 1]
                    if math.hypot(x1 - x2, y1 - y2) < 1e-6: continue
                    lines.append({'Layer': LAYERS.index(L), 'X1': round(x1, 3), 'Y1': round(y1, 3),
                                  'X2': round(x2, 3), 'Y2': round(y2, 3)})
            if ok:
                best = (L, lines); break
        if not best:
            print('SKIP-route', net, 'last', last_err)
            still.append(net); continue
        L, lines = best
        for p in pins:
            v = vmap.get(id(p))
            if v:
                # 底部短桩
                lines.insert(0, {'Layer': LAYERS.index(2), 'X1': p['x'], 'Y1': p['y'], 'X2': v[0], 'Y2': v[1]})
                if [v[0], v[1]] not in vias:
                    vias.append([v[0], v[1]])
        for seg in lines:
            raster_line(track_block, LAYERS[seg['Layer']], seg['X1'], seg['Y1'], seg['X2'], seg['Y2'], TRACK_INFLATE)
        for v in [[v[0], v[1]] for p in pins if (v := vmap.get(id(p)))]:
            for L2 in LAYERS:
                raster_line(track_block, L2, v[0], v[1], v[0], v[1], 20.0)
        out.append({'net': net, 'width': 6.0, 'lines': lines,
                    'vias': [[v[0], v[1]] for p in pins if (v := vmap.get(id(p)))] or [], 'failed': False})
        print('OK', net, 'L', L, 'lines', len(lines), 'vias', len([p for p in pins if vmap.get(id(p))]))

    plan2 = plan + out
    json.dump(plan2, open('.work/auth/b1_full_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('routed', len(out), 'still', len(still), still)
    json.dump({'routed': len(out), 'total': len(failed), 'still': still},
              open('.work/auth/b1_full_route_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
