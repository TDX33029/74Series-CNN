#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B1 六层无过孔栅格布线器（离线）。输出 plan-apply 计划。"""
import json, math, heapq, argparse, time, os
from collections import defaultdict, Counter

STEP = 5
CLEAR = 6.0
TRACK_W = 6.0
PAD_INFLATE = 11.0  # 5mil 栅格 + 斜线/圆角余量
TRACK_INFLATE = 14.0
BOARD_W, BOARD_H = 3937.008, 3228.3465
LAYERS = [1, 2, 15, 16, 17, 18]
LNAME = {1: 'Top', 2: 'Bottom', 15: 'Inner1', 16: 'Inner2', 17: 'Inner3', 18: 'Inner4'}
NX = int(BOARD_W // STEP) + 1
NY = int(BOARD_H // STEP) + 1

def rot_pt(x, y, cx, cy, deg):
    if not deg:
        return x - cx, y - cy
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    dx, dy = x - cx, y - cy
    return dx * c + dy * s, -dx * s + dy * c

def inside(pad, x, y, infl=0.0):
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    kind = sh[0]
    w = float(sh[1]); h = float(sh[2])
    deg = float(sh[3]) if len(sh) > 3 else float(pad.get('rotation', 0) or 0)
    u, v = rot_pt(x, y, pad['x'], pad['y'], deg)
    if kind == 'RECT':
        return abs(u) <= w / 2 + infl and abs(v) <= h / 2 + infl
    # ELLIPSE / OVAL / circle
    rx, ry = w / 2 + infl, h / 2 + infl
    if rx <= 0 or ry <= 0:
        return False
    return (u * u) / (rx * rx) + (v * v) / (ry * ry) <= 1.0

def raster_pad(block, pad, layers, infl):
    x, y = pad['x'], pad['y']
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    w = float(sh[1]); h = float(sh[2])
    r = max(w, h) / 2 + infl
    ix0 = max(0, int((x - r) // STEP)); ix1 = min(NX - 1, int((x + r) // STEP) + 1)
    iy0 = max(0, int((y - r) // STEP)); iy1 = min(NY - 1, int((y + r) // STEP) + 1)
    for iy in range(iy0, iy1 + 1):
        yy = iy * STEP
        for ix in range(ix0, ix1 + 1):
            xx = ix * STEP
            if inside(pad, xx, yy, infl):
                for L in layers:
                    block[L][iy, ix] = True

def raster_line(block, L, x1, y1, x2, y2, infl):
    r = infl
    ix0 = max(0, int((min(x1, x2) - r) // STEP)); ix1 = min(NX - 1, int((max(x1, x2) + r) // STEP) + 1)
    iy0 = max(0, int((min(y1, y2) - r) // STEP)); iy1 = min(NY - 1, int((max(y1, y2) + r) // STEP) + 1)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    b = block[L]
    for iy in range(iy0, iy1 + 1):
        yy = iy * STEP
        for ix in range(ix0, ix1 + 1):
            xx = ix * STEP
            if l2 == 0:
                d2 = (xx - x1) ** 2 + (yy - y1) ** 2
            else:
                t = ((xx - x1) * dx + (yy - y1) * dy) / l2
                t = max(0.0, min(1.0, t))
                px, py = x1 + t * dx, y1 + t * dy
                d2 = (xx - px) ** 2 + (yy - py) ** 2
            if d2 <= r * r:
                b[iy, ix] = True

def pad_allow_indices(pad, infl=PAD_INFLATE):
    x, y = pad['x'], pad['y']
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    w = float(sh[1]); h = float(sh[2])
    r = max(w, h) / 2 + infl
    out = set()
    for iy in range(max(0, int((y - r) // STEP)), min(NY - 1, int((y + r) // STEP) + 1) + 1):
        for ix in range(max(0, int((x - r) // STEP)), min(NX - 1, int((x + r) // STEP) + 1) + 1):
            if inside(pad, ix * STEP, iy * STEP, infl):
                out.add((ix, iy))
    return out

def octile(ax, ay, bx, by):
    dx = abs(ax - bx); dy = abs(ay - by)
    return (dx + dy) + (math.sqrt(2) - 2) * min(dx, dy) * STEP

DIRS = [(1, 0, STEP), (-1, 0, STEP), (0, 1, STEP), (0, -1, STEP),
        (1, 1, STEP * math.sqrt(2)), (1, -1, STEP * math.sqrt(2)),
        (-1, 1, STEP * math.sqrt(2)), (-1, -1, STEP * math.sqrt(2))]

def astar(L, start, goal, pad_block, track_block, allow):
    sx, sy = start; gx, gy = goal
    if sx < 0 or sy < 0 or sx >= NX or sy >= NY or gx < 0 or gy < 0 or gx >= NX or gy >= NY:
        return None
    def blocked(ix, iy):
        if ix < 0 or iy < 0 or ix >= NX or iy >= NY:
            return True
        if (ix, iy) in allow:
            return False
        return bool(pad_block[L][iy, ix] or track_block[L][iy, ix])
    if blocked(sx, sy) and (sx, sy) not in allow:
        return None
    if blocked(gx, gy) and (gx, gy) not in allow:
        return None
    openh = [(octile(sx, sy, gx, gy), 0.0, (sx, sy))]
    gsc = {(sx, sy): 0.0}
    parent = {}
    closed = set()
    limit = 2000000
    while openh:
        f, g, cur = heapq.heappop(openh)
        if cur in closed:
            continue
        if cur == (gx, gy):
            path = [cur]
            while cur in parent:
                cur = parent[cur]; path.append(cur)
            path.reverse()
            return path
        closed.add(cur)
        if len(closed) > limit:
            return None
        cx, cy = cur
        for dx, dy, cost in DIRS:
            nx, ny = cx + dx, cy + dy
            if blocked(nx, ny):
                continue
            if dx and dy:
                if blocked(cx + dx, cy) or blocked(cx, cy + dy):
                    continue
            ng = g + cost
            old = gsc.get((nx, ny))
            if old is None or ng < old - 1e-9:
                gsc[(nx, ny)] = ng
                parent[(nx, ny)] = cur
                heapq.heappush(openh, (ng + octile(nx, ny, gx, gy) + 0.01 * len(closed), ng, (nx, ny)))
    return None

def simplify(path, L, blocked, allow):
    # 合并同向连续段
    if len(path) <= 2:
        return path
    def is_blocked(ix, iy):
        if ix < 0 or iy < 0 or ix >= NX or iy >= NY:
            return True
        if (ix, iy) in allow:
            return False
        return bool(blocked(ix, iy))
    def clear(a, b):
        x0, y0 = a; x1, y1 = b
        dx, dy = x1 - x0, y1 - y0
        n = max(abs(dx), abs(dy))
        for k in range(1, n):
            x = int(round(x0 + dx * k / n))
            y = int(round(y0 + dy * k / n))
            if is_blocked(x, y):
                return False
        return True
    def dir_ok(a, b):
        dx = b[0] - a[0]; dy = b[1] - a[1]
        return dx == 0 or dy == 0 or abs(dx) == abs(dy)
    out = [path[0]]
    i = 0
    n = len(path)
    while i < n - 1:
        j = n - 1
        while j > i + 1:
            if dir_ok(path[i], path[j]) and clear(path[i], path[j]):
                break
            j -= 1
        out.append(path[j])
        i = j
    return out

def simplify_old(path):
    if len(path) <= 2:
        return path
    out = [path[0]]
    for i in range(1, len(path) - 1):
        x0, y0 = out[-1]; x1, y1 = path[i]; x2, y2 = path[i + 1]
        if (x1 - x0, y1 - y0) == (x2 - x1, y2 - y1):
            continue
        out.append(path[i])
    out.append(path[-1])
    return out

def mst_edges(pins):
    if len(pins) <= 1:
        return []
    edges = []
    for i in range(len(pins)):
        for j in range(i + 1, len(pins)):
            d = math.hypot(pins[i]['x'] - pins[j]['x'], pins[i]['y'] - pins[j]['y'])
            edges.append((d, i, j))
    edges.sort()
    par = list(range(len(pins)))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    out = []
    for d, i, j in edges:
        a, b = find(i), find(j)
        if a != b:
            par[a] = b
            out.append((pins[i], pins[j]))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', default=r'tools\split_rebuild_20261126\.work\auth\b1_clean.json')
    ap.add_argument('--out', default=r'tools\split_rebuild_20261126\.work\auth\b1_grid_plan.json')
    ap.add_argument('--report', default=r'tools\split_rebuild_20261126\.work\auth\b1_grid_route_report.json')
    ap.add_argument('--only', default=None)
    ap.add_argument('--max-nets', type=int, default=0)
    ap.add_argument('--seed-plan', default=None)
    args = ap.parse_args()
    t0 = time.time()
    d = json.load(open(args.board, encoding='utf-8'))
    pad_block = {L: [[False] * NX for _ in range(NY)] for L in LAYERS}  # list rows (y,x)
    import numpy as np
    pad_block = {L: np.zeros((NY, NX), dtype=bool) for L in LAYERS}
    track_block = {L: np.zeros((NY, NX), dtype=bool) for L in LAYERS}
    nets = defaultdict(list)
    pads_all = []
    for c in d['components']:
        for p in c['pads']:
            p = dict(p); p['ref'] = c['designator']; p['compLayer'] = c['layer']
            p['pad'] = p.get('pad') or p.get('padNumber')
            pads_all.append(p)
            nets[p['net']].append(p)
    # 静态焊盘障碍：所有网络焊盘都算（含电源/空网）
    for p in pads_all:
        ls = LAYERS if p.get('layer') == 12 else [p.get('layer')]
        ls = [L for L in ls if L in LAYERS]
        raster_pad(pad_block, p, ls, PAD_INFLATE)
    # 板边 8mil
    for L in LAYERS:
        pad_block[L][0:3, :] = True; pad_block[L][-3:, :] = True
        pad_block[L][:, 0:3] = True; pad_block[L][:, -3:] = True

    seed_entries = []
    seed_nets = set()
    if args.seed_plan:
        seed_entries = json.load(open(args.seed_plan, encoding='utf-8'))
        for e in seed_entries:
            seed_nets.add(e['net'])
            for s in e.get('lines', []):
                L = LAYERS[s['Layer']]
                raster_line(track_block, L, s['X1'], s['Y1'], s['X2'], s['Y2'], TRACK_INFLATE)
            for v in e.get('vias', []):
                for L in LAYERS:
                    raster_line(track_block, L, v[0], v[1], v[0], v[1], 20.0)
        print('seed', len(seed_entries), 'nets', len(seed_nets))

    route_nets = []
    for net, pins in nets.items():
        if net in ('GND', '+5V', '+VLED') or not net or net.startswith('UNCONNECTED') or len(pins) < 2:
            continue
        if net in seed_nets:
            continue
        smd = any(p.get('layer') != 12 for p in pins)
        n = {'net': net, 'pins': pins, 'smd': smd}
        route_nets.append(n)

    # 层分配
    load = {L: 0.0 for L in LAYERS}
    for n in route_nets:
        n['layer'] = None
    # bottom：含 SMD 焊盘的网必须下铜层
    for n in route_nets:
        if n['smd']:
            n['layer'] = 2
            load[2] += sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in mst_edges(n['pins']))
    # J1 分组
    def j1group(n):
        pads = [int(p['pad']) for p in n['pins'] if p['ref'] == 'J1' and str(p['pad']).isdigit()]
        if not pads:
            return None
        q = min(pads)
        if 11 <= q <= 16: return 15
        if 17 <= q <= 22: return 16
        if 23 <= q <= 28: return 17
        if 29 <= q <= 34: return 18
        if 35 <= q <= 40: return 1
        return None
    for n in route_nets:
        if n['layer'] is not None:
            continue
        g = j1group(n)
        if g: n['layer'] = g
        elif n['net'] == 'CLK': n['layer'] = 1
    # 其余内部网：按线长贪心均衡到 5 层
    rest = [n for n in route_nets if n['layer'] is None]
    rest.sort(key=lambda n: -sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in mst_edges(n['pins'])))
    for n in rest:
        cand = [15, 16, 17, 18, 1]
        L = min(cand, key=lambda z: (load[z], z))
        n['layer'] = L
        load[L] += sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in mst_edges(n['pins']))
    print('层分配', Counter(n['layer'] for n in route_nets), 'load', {k: round(v) for k, v in load.items()})

    # 先布 bottom 的本地网，再布 TH 网：短网优先
    def netlen(n):
        return sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in mst_edges(n['pins']))
    order = sorted(route_nets, key=lambda n: (0 if n['layer'] == 2 else 1,
                   netlen(n)))
    if args.only:
        order = [n for n in order if n['net'] == args.only]
    if args.max_nets:
        order = order[:args.max_nets]

    plan = []
    report = []
    failed = []
    for ni, n in enumerate(order):
        pins = n['pins']
        # TH 网允许换层重试；SMD 网只能 bottom（暂不做 via）
        trial = [n['layer']]
        if not n['smd']:
            trial += [L for L in [15, 16, 17, 18, 1, 2] if L != n['layer']]
        lines = None
        err = None
        L_used = None
        for L in trial:
            # 同网焊盘允许区
            allow = set()
            for p in pins:
                allow |= pad_allow_indices(p, PAD_INFLATE)
            def snap(p):
                return (int(round(p['x'] / STEP)), int(round(p['y'] / STEP)))
            anchors = [snap(p) for p in pins]
            edges = mst_edges(pins)
            lines = []
            err = None
            idx = {id(p): i for i, p in enumerate(pins)}
            par = list(range(len(pins)))
            def find(a):
                while par[a] != a:
                    par[a] = par[par[a]]; a = par[a]
                return a
            def union(a, b):
                ra, rb = find(a), find(b)
                if ra != rb: par[ra] = rb
            for A, B in edges:
                ia, ib = idx[id(A)], idx[id(B)]
                sa, sb = anchors[ia], anchors[ib]
                path = astar(L, sa, sb, pad_block, track_block, allow)
                if path is None:
                    err = f'{A["ref"]}.{A["pad"]}->{B["ref"]}.{B["pad"]} no path on L{L}'
                    break
                path = simplify(path, L, lambda ix, iy: bool(pad_block[L][iy, ix] or track_block[L][iy, ix]), allow)
                pts = [(A['x'], A['y'])] + [(ix * STEP, iy * STEP) for ix, iy in path] + [(B['x'], B['y'])]
                clean = [pts[0]]
                for q in pts[1:]:
                    if abs(q[0] - clean[-1][0]) < 1e-6 and abs(q[1] - clean[-1][1]) < 1e-6:
                        continue
                    clean.append(q)
                for k in range(len(clean) - 1):
                    x1, y1 = clean[k]; x2, y2 = clean[k + 1]
                    if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6: continue
                    lines.append({'Layer': LAYERS.index(L), 'X1': round(x1, 3), 'Y1': round(y1, 3),
                                  'X2': round(x2, 3), 'Y2': round(y2, 3)})
                union(ia, ib)
            if err is None:
                L_used = L
                break
        if err:
            failed.append({'net': n['net'], 'layer': LNAME[n['layer']], 'error': err})
            print(f'[{ni+1}/{len(order)}] FAIL {n["net"]} L{LNAME[n["layer"]]} {err}')
            continue
        L = L_used
        n['layer'] = L
        # 提交到占用
        for seg in lines:
            raster_line(track_block, L, seg['X1'], seg['Y1'], seg['X2'], seg['Y2'], TRACK_INFLATE)
        plan.append({'net': n['net'], 'width': TRACK_W, 'lines': lines, 'vias': [], 'failed': False})
        report.append({'net': n['net'], 'layer': LNAME[L], 'lines': len(lines),
                       'length': round(sum(math.hypot(s['X1']-s['X2'], s['Y1']-s['Y2']) for s in lines))})
        if (ni + 1) % 10 == 0:
            print(f'[{ni+1}/{len(order)}] {n["net"]} L{LNAME[L]} lines={len(lines)} elapsed={time.time()-t0:.1f}s')

    json.dump(seed_entries + plan, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'plan_nets': len(seed_entries) + len(plan), 'seed_nets': len(seed_entries), 'failed': failed, 'report': report,
               'assign': Counter(n['layer'] for n in route_nets),
               'elapsed': round(time.time()-t0, 1)}, open(args.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'DONE plan={len(plan)} failed={len(failed)} elapsed={time.time()-t0:.1f}s')
    for f in failed[:20]:
        print('FAIL', f)

if __name__ == '__main__':
    main()
