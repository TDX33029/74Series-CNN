#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 multi-layer grid router.

Key capability the old single-layer router lacked:
  * A* state = (ix, iy, layer_index)
  * layer change is allowed ONLY on a TH pad of the SAME net (TH pad is a
    physical via barrel through all 6 layers) -> zero extra via, zero DRC risk.
  * SMD pads anchor on their own layer only.

Output: plan-apply JSON (Layer = plan index 0..5 -> 1,2,15,16,17,18).
"""
import json, math, heapq, time, argparse, sys, os
import numpy as np
from collections import defaultdict

STEP = 5
LAYERS = [1, 2, 15, 16, 17, 18]
LIDX = {L: i for i, L in enumerate(LAYERS)}
LNAME = {1: 'Top', 2: 'Bottom', 15: 'Inner1', 16: 'Inner2', 17: 'Inner3', 18: 'Inner4'}
BOARD_W, BOARD_H = 3937.008, 3228.3465
NX = int(BOARD_W // STEP) + 1
NY = int(BOARD_H // STEP) + 1
NL = len(LAYERS)
PAD_INFLATE = 11.0
TRACK_INFLATE = 14.0
TRACK_W = 6.0
POWER = {'GND', '+5V', '+VLED'}
EXCH_COST = 8.0          # cost of a layer change at a TH hub
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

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
    rx, ry = w / 2 + infl, h / 2 + infl
    if rx <= 0 or ry <= 0:
        return False
    return (u * u) / (rx * rx) + (v * v) / (ry * ry) <= 1.0

def raster_pad(arr, pad, li_list, infl):
    x, y = pad['x'], pad['y']
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    r = max(float(sh[1]), float(sh[2])) / 2 + infl
    ix0 = max(0, int((x - r) // STEP)); ix1 = min(NX - 1, int((x + r) // STEP) + 1)
    iy0 = max(0, int((y - r) // STEP)); iy1 = min(NY - 1, int((y + r) // STEP) + 1)
    for iy in range(iy0, iy1 + 1):
        yy = iy * STEP
        for ix in range(ix0, ix1 + 1):
            if inside(pad, ix * STEP, yy, infl):
                for li in li_list:
                    arr[li, iy, ix] = True

def raster_line(arr, li, x1, y1, x2, y2, infl):
    ix0 = max(0, int((min(x1, x2) - infl) // STEP)); ix1 = min(NX - 1, int((max(x1, x2) + infl) // STEP) + 1)
    iy0 = max(0, int((min(y1, y2) - infl) // STEP)); iy1 = min(NY - 1, int((max(y1, y2) + infl) // STEP) + 1)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    b = arr[li]
    for iy in range(iy0, iy1 + 1):
        yy = iy * STEP
        for ix in range(ix0, ix1 + 1):
            xx = ix * STEP
            if l2 == 0:
                d2 = (xx - x1) ** 2 + (yy - y1) ** 2
            else:
                t = ((xx - x1) * dx + (yy - y1) * dy) / l2
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                px, py = x1 + t * dx, y1 + t * dy
                d2 = (xx - px) ** 2 + (yy - py) ** 2
            if d2 <= infl * infl:
                b[iy, ix] = True

def footprint_indices(pad, infl):
    x, y = pad['x'], pad['y']
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    r = max(float(sh[1]), float(sh[2])) / 2 + infl
    out = set()
    for iy in range(max(0, int((y - r) // STEP)), min(NY - 1, int((y + r) // STEP) + 1) + 1):
        for ix in range(max(0, int((x - r) // STEP)), min(NX - 1, int((x + r) // STEP) + 1) + 1):
            if inside(pad, ix * STEP, iy * STEP, infl):
                out.add((ix, iy))
    return out

def octile(ax, ay, bx, by):
    dx = abs(ax - bx); dy = abs(ay - by)
    return (dx + dy) * STEP + (math.sqrt(2) - 2) * min(dx, dy) * STEP

def mst_edges_idx(pins):
    """Kruskal MST returning (i, j, dist) pin indices."""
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
            out.append((i, j, d))
    return out


def mst_edges(pins):
    return [(pins[i], pins[j]) for i, j, _d in mst_edges_idx(pins)]


class Router:
    def __init__(self, pads, nets):
        self.pads = pads
        self.nets = nets
        self.blocked = np.zeros((NL, NY, NX), dtype=bool)
        self.tracks = np.zeros((NL, NY, NX), dtype=bool)
        self.self_net = None      # copper of the net currently being routed
        self.free = None          # per-net traversable mask
        self.hw = 1.5
        self.limit = 500000
        for p in pads:
            ls = list(range(NL)) if p.get('layer') == 12 else ([LIDX[p['layer']]] if p.get('layer') in LIDX else [])
            if ls:
                raster_pad(self.blocked, p, ls, PAD_INFLATE)
        for li in range(NL):
            self.blocked[li, 0:3, :] = True; self.blocked[li, -3:, :] = True
            self.blocked[li, :, 0:3] = True; self.blocked[li, :, -3:] = True

    def allow_sets(self, pins):
        allow_th, allow_smd = set(), set()
        for p in pins:
            idxs = footprint_indices(p, PAD_INFLATE)
            if p.get('layer') == 12:
                allow_th |= idxs
            else:
                allow_smd |= idxs
        return allow_th, allow_smd

    def blocked_at(self, li, ix, iy, allow_th=None, allow_smd=None):
        # single numpy lookup; per-net allow masks are pre-baked into self.free
        return not self.free[li, iy, ix]

    def begin_net(self, allow_th, allow_smd):
        free = ~(self.blocked | self.tracks)
        # allow unlocks the PAD block only; existing copper of other nets
        # must keep blocking even inside this net's pad halo.
        for (ix, iy) in allow_th:
            free[:, iy, ix] = ~self.tracks[:, iy, ix]
        for (ix, iy) in allow_smd:
            free[1, iy, ix] = not bool(self.tracks[1, iy, ix])
        self.free = free

    def pin_states(self, p, allow_th, allow_smd):
        # exactly ONE anchor per pin (the pad-centre grid node): every track of
        # this net therefore leaves/enters the same point and stays connected.
        ix = int(round(p['x'] / STEP))
        iy = int(round(p['y'] / STEP))
        if p.get('layer') == 12:
            return [(ix, iy, li) for li in range(NL)]
        return [(ix, iy, LIDX[p['layer']])]

    def astar(self, start_states, goal_states, allow_th, allow_smd, goal_xy=None, limit=None):
        if limit is None:
            limit = self.limit
        gset = set(goal_states)
        gx0, gy0 = goal_xy if goal_xy else (goal_states[0][0], goal_states[0][1])
        HW = self.hw   # weighted heuristic: path optimality traded for speed
        h = heapq
        openh = []
        gsc = {}
        parent = {}
        closed = set()
        for (ix, iy, li) in start_states:
            if self.blocked_at(li, ix, iy, allow_th, allow_smd):
                continue
            s = (li * NY + iy) * NX + ix
            gsc[s] = 0.0
            openh.append((HW * octile(ix, iy, gx0, gy0), 0.0, s))
        cnt = 0
        while openh:
            f, g, s = h.heappop(openh)
            if s in closed:
                continue
            ix = s % NX
            iy = (s // NX) % NY
            li = s // (NX * NY)
            if (ix, iy, li) in gset:
                path = [(ix, iy, li)]
                cur = s
                while cur in parent:
                    cur = parent[cur]
                    cx = cur % NX
                    cy = (cur // NX) % NY
                    cl = cur // (NX * NY)
                    path.append((cx, cy, cl))
                path.reverse()
                self.last_explored = cnt
                return path
            closed.add(s)
            cnt += 1
            if cnt > limit:
                self.last_explored = cnt
                return None
            for dx, dy in DIRS:
                nx_, ny_ = ix + dx, iy + dy
                if nx_ < 0 or ny_ < 0 or nx_ >= NX or ny_ >= NY:
                    continue
                if self.blocked_at(li, nx_, ny_, allow_th, allow_smd):
                    continue
                if dx and dy:
                    if self.blocked_at(li, ix + dx, iy, allow_th, allow_smd) or \
                       self.blocked_at(li, ix, iy + dy, allow_th, allow_smd):
                        continue
                ns = (li * NY + ny_) * NX + nx_
                ng = g + (STEP * math.sqrt(2) if dx and dy else STEP)
                old = gsc.get(ns)
                if old is None or ng < old - 1e-9:
                    gsc[ns] = ng
                    parent[ns] = s
                    h.heappush(openh, (ng + HW * octile(nx_, ny_, gx0, gy0), ng, ns))
            # layer change only on this net's TH pad
            if (ix, iy) in allow_th:
                for lj in range(NL):
                    if lj == li:
                        continue
                    if self.blocked_at(lj, ix, iy, allow_th, allow_smd):
                        continue
                    ns = (lj * NY + iy) * NX + ix
                    ng = g + EXCH_COST
                    old = gsc.get(ns)
                    if old is None or ng < old - 1e-9:
                        gsc[ns] = ng
                        parent[ns] = s
                        h.heappush(openh, (ng, ng, ns))
        return None

    def commit(self, path):
        for (ix, iy, li) in path:
            raster_line(self.tracks, li, ix * STEP, iy * STEP, ix * STEP, iy * STEP, TRACK_INFLATE)
            raster_line(self.free, li, ix * STEP, iy * STEP, ix * STEP, iy * STEP, TRACK_INFLATE)

    def commit_seg(self, li, x1, y1, x2, y2):
        raster_line(self.tracks, li, x1, y1, x2, y2, TRACK_INFLATE)
        # only open the copper itself for this net, never the clearance ring:
        # opening the full inflate ring would erase neighbouring pad blocks.
        raster_line(self.free, li, x1, y1, x2, y2, TRACK_W / 2)

def _clear(a, b, blocked_fn):
    x0, y0 = a; x1, y1 = b
    dx, dy = x1 - x0, y1 - y0
    n = max(abs(dx), abs(dy))
    if n == 0:
        return not blocked_fn(x0, y0)
    for k in range(1, n + 1):
        x = int(round(x0 + dx * k / n)); y = int(round(y0 + dy * k / n))
        if blocked_fn(x, y):
            return False
    return True


def _link(a, b, blocked_fn):
    """Link a->b with at most 2 axis/45-degree segments. Returns points after a."""
    ax, ay = a; bx, by = b
    dx = bx - ax; dy = by - ay
    if dx == 0 or dy == 0 or abs(dx) == abs(dy):
        return [b] if _clear(a, b, blocked_fn) else None
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    d45 = min(abs(dx), abs(dy))
    # 45 first, then straight
    p = (ax + sx * d45, ay + sy * d45)
    if p != b and p != a and _clear(a, p, blocked_fn) and _clear(p, b, blocked_fn):
        return [p, b]
    # straight first, then 45
    p = (bx - sx * d45, by - sy * d45)
    if p != b and p != a and _clear(a, p, blocked_fn) and _clear(p, b, blocked_fn):
        return [p, b]
    # horizontal then vertical
    p = (bx, ay)
    if p != b and p != a and _clear(a, p, blocked_fn) and _clear(p, b, blocked_fn):
        return [p, b]
    # vertical then horizontal
    p = (ax, by)
    if p != b and p != a and _clear(a, p, blocked_fn) and _clear(p, b, blocked_fn):
        return [p, b]
    return None


def simplify_run(run, blocked_fn):
    """Reduce a 5-mil grid path to few H/V/45-degree segments."""
    if len(run) <= 2:
        return run
    out = [run[0]]
    i = 0
    n = len(run)
    while i < n - 1:
        j = n - 1
        linked = None
        while j > i:
            linked = _link(run[i], run[j], blocked_fn)
            if linked:
                break
            j -= 1
        if linked:
            out.extend(linked)
            i = j
        else:
            out.append(run[i + 1])
            i += 1
    return out


def path_to_lines(path, net, router, pins):
    """convert (ix,iy,li) path into plan lines, merging straight runs."""
    allow_th, allow_smd = router.allow_sets(pins)
    segs = []
    runs = []
    cur_li = path[0][2]; cur = [(path[0][0], path[0][1])]
    for (ix, iy, li) in path[1:]:
        if li == cur_li:
            cur.append((ix, iy))
        else:
            runs.append((cur_li, cur))
            cur_li = li
            cur = [(ix, iy)]
    runs.append((cur_li, cur))
    for k, (li, run) in enumerate(runs):
        bf = lambda x, y, li=li: router.blocked_at(li, x, y, allow_th, allow_smd)
        reduced = simplify_run(run, bf)
        pts = [(ix * STEP, iy * STEP) for ix, iy in reduced]
        for m in range(len(pts) - 1):
            x1, y1 = pts[m]; x2, y2 = pts[m + 1]
            if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                continue
            segs.append({'Layer': li, 'X1': round(x1, 3), 'Y1': round(y1, 3),
                         'X2': round(x2, 3), 'Y2': round(y2, 3)})
    # attach real pad centres
    p0, p1 = pins[0], pins[1]
    if segs:
        first = segs[0]
        if abs(first['X1'] - p0['x']) > 1e-9 or abs(first['Y1'] - p0['y']) > 1e-9:
            segs.insert(0, {'Layer': first['Layer'], 'X1': round(p0['x'], 3), 'Y1': round(p0['y'], 3),
                            'X2': round(first['X1'], 3), 'Y2': round(first['Y1'], 3)})
        last = segs[-1]
        if abs(last['X2'] - p1['x']) > 1e-9 or abs(last['Y2'] - p1['y']) > 1e-9:
            segs.append({'Layer': last['Layer'], 'X1': round(last['X2'], 3), 'Y1': round(last['Y2'], 3),
                         'X2': round(p1['x'], 3), 'Y2': round(p1['y'], 3)})
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', default=r'.work\auth\b1_dump_20261201.json')
    ap.add_argument('--out', default=r'.work\auth\b1_ml_plan.json')
    ap.add_argument('--report', default=r'.work\auth\b1_ml_report.json')
    ap.add_argument('--only', default=None)
    ap.add_argument('--max-nets', type=int, default=0)
    ap.add_argument('--no-led-last', action='store_true')
    ap.add_argument('--hw', type=float, default=1.5)
    ap.add_argument('--limit', type=int, default=500000)
    ap.add_argument('--seed-plan', default=None, help='existing plan whose copper is kept as obstacle')
    args = ap.parse_args()
    t0 = time.time()

    d = json.load(open(args.board, encoding='utf-8'))
    pads = []
    nets = defaultdict(list)
    for c in d['components']:
        for p in c['pads']:
            p = dict(p)
            p['ref'] = c['designator']
            p['pad'] = p.get('padNumber') or p.get('pad')
            pads.append(p)
            if p.get('net'):
                nets[p['net']].append(p)

    def short(n): return n.split('/')[-1]

    route_nets = []
    for net, pins in nets.items():
        if not net or short(net) in POWER or net.startswith('UNCONNECTED') or len(pins) < 2:
            continue
        ls = set(p.get('layer') for p in pins)
        kind = 'smd_only' if ls == {2} else ('th_only' if ls == {12} else 'mixed')
        led = any(str(p['ref']).upper().startswith('LED') for p in pins)
        mst = mst_edges(pins)
        length = sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in mst)
        route_nets.append({'net': net, 'short': short(net), 'pins': pins, 'kind': kind,
                           'led': led, 'len': length, 'mst': mst})

    grp = {'smd_only': 0, 'mixed': 1, 'th_only': 2}
    def key(n):
        led_rank = 1 if (n['led'] and not args.no_led_last) else 0
        # short nets first (local nets have no detour room), long nets last
        return (led_rank, grp[n['kind']], n['len'], n['net'])
    route_nets.sort(key=key)
    if args.only:
        route_nets = [n for n in route_nets if n['short'] == args.only or n['net'] == args.only]
    if args.max_nets:
        route_nets = route_nets[:args.max_nets]

    print(f'signal nets to route: {len(route_nets)}  '
          f'(smd_only={sum(1 for n in route_nets if n["kind"]=="smd_only")}, '
          f'mixed={sum(1 for n in route_nets if n["kind"]=="mixed")}, '
          f'th_only={sum(1 for n in route_nets if n["kind"]=="th_only")}, '
          f'led={sum(1 for n in route_nets if n["led"])})')

    router = Router(pads, nets)
    router.hw = args.hw
    router.limit = args.limit
    seed_entries = []
    if args.seed_plan:
        seed_entries = json.load(open(args.seed_plan, encoding='utf-8'))
        seed_nets = set()
        for e in seed_entries:
            if not e.get('lines'):
                continue
            seed_nets.add(e['net'])
            for s in e['lines']:
                raster_line(router.tracks, s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2'], TRACK_INFLATE)
            for v in e.get('vias') or []:
                for li in range(NL):
                    raster_line(router.tracks, li, v[0], v[1], v[0], v[1], 20.0)
        route_nets = [n for n in route_nets if n['net'] not in seed_nets]
        print(f'seed plan: {len(seed_nets)} nets kept, {len(route_nets)} nets left to route')
    plan, report, failed = [], [], []
    for ni, n in enumerate(route_nets):
        pins = n['pins']
        allow_th, allow_smd = router.allow_sets(pins)
        router.begin_net(allow_th, allow_smd)
        segs, vias, err = [], [], None
        connected = {0}
        for (A, B) in n['mst']:
            ia = pins.index(A); ib = pins.index(B)
            target = B if ia in connected else A
            it = ib if ia in connected else ia
            starts = []
            for k in sorted(connected):
                starts += router.pin_states(pins[k], allow_th, allow_smd)
            goals = router.pin_states(pins[it], allow_th, allow_smd)
            path = router.astar(starts, goals, allow_th, allow_smd,
                                goal_xy=(pins[it]['x'], pins[it]['y']))
            if not path:
                err = f'{A["ref"]}.{A["pad"]}->{B["ref"]}.{B["pad"]} no path'
                break
            runs = []
            cur_li = path[0][2]; cur = [(path[0][0], path[0][1])]
            for (ix, iy, li) in path[1:]:
                if li == cur_li:
                    cur.append((ix, iy))
                else:
                    runs.append((cur_li, cur)); cur_li = li; cur = [(ix, iy)]
            runs.append((cur_li, cur))
            for (li, run) in runs:
                bf = lambda x, y, li=li: router.blocked_at(li, x, y, allow_th, allow_smd)
                reduced = simplify_run(run, bf)
                pts = [(ix * STEP, iy * STEP) for ix, iy in reduced]
                for m in range(len(pts) - 1):
                    x1, y1 = pts[m]; x2, y2 = pts[m + 1]
                    if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                        continue
                    segs.append({'Layer': li, 'X1': round(x1, 3), 'Y1': round(y1, 3),
                                 'X2': round(x2, 3), 'Y2': round(y2, 3)})
                    router.commit_seg(li, x1, y1, x2, y2)
            connected.add(it)
        if err:
            failed.append({'net': n['short'], 'kind': n['kind'], 'led': n['led'], 'error': err})
            print(f'[{ni+1}/{len(route_nets)}] FAIL {n["short"]} ({n["kind"]}) {err}')
            plan.append({'net': n['net'], 'width': TRACK_W, 'lines': [], 'vias': [], 'failed': True})
            continue
        # attach true pad centres to each MST edge: skip, path already snapped
        lay = sorted(set(s['Layer'] for s in segs))
        plan.append({'net': n['net'], 'width': TRACK_W, 'lines': segs, 'vias': vias, 'failed': False})
        report.append({'net': n['short'], 'kind': n['kind'], 'led': n['led'],
                       'layers': [LNAME[LAYERS[i]] for i in lay],
                       'lines': len(segs),
                       'length': round(sum(math.hypot(s['X1'] - s['X2'], s['Y1'] - s['Y2']) for s in segs))})
        if (ni + 1) % 10 == 0:
            print(f'[{ni+1}/{len(route_nets)}] {n["short"]} layers={[LNAME[LAYERS[i]] for i in lay]} '
                  f'lines={len(segs)} elapsed={time.time()-t0:.1f}s')

    json.dump(seed_entries + plan, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'plan_nets': len(plan), 'ok_nets': len(report), 'failed': failed, 'report': report,
               'signal_nets_total': len(route_nets), 'elapsed': round(time.time() - t0, 1)},
              open(args.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'DONE ok={len(report)} failed={len(failed)} segs={sum(len(e["lines"]) for e in plan)} '
          f'elapsed={time.time()-t0:.1f}s')
    for f in failed:
        print(' FAIL', f['net'], f['kind'], f['error'])


if __name__ == '__main__':
    main()
