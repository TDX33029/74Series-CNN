#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R_CONV1-1 fresh offline router (v2).

Rules honoured:
  - every signal net routed net-by-net (no autorouter)
  - every segment horizontal / vertical / 45 degrees only
  - one layer per edge, no mid-edge layer changes -> zero vias
  - simple 1-2 bend paths are tried before maze search
  - short local nets first so DIP pad escapes are not sealed
  - LED-related nets last (lowest priority)
  - GND / +5V / +VLED are not routed here
"""
import json, io, math, heapq, time, argparse, sys
from collections import defaultdict
import numpy as np

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BOARD_W, BOARD_H = 3937.008, 3228.346
STEP = 4.0
NX = int(round(BOARD_W / STEP)) + 1
NY = int(round(BOARD_H / STEP)) + 1
LAYERS = [1, 2, 15, 16, 17, 18]
LIDX = {L: i for i, L in enumerate(LAYERS)}
NL = len(LAYERS)

TRACK_W = 6.0
TRACK_HW = TRACK_W / 2.0
PAD_CLR = 5.98
TRACK_CLR = 4.02
EDGE_CLR = 11.8
PAD_INFLATE = 10.0          # need 8.98 (incl. diagonal corner margin)
TRACK_INFLATE = 10.5        # need 10.02
EDGE_INFLATE = 15.0         # need 14.8

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
DIR_COST = [STEP, STEP, STEP, STEP,
            STEP * math.sqrt(2), STEP * math.sqrt(2),
            STEP * math.sqrt(2), STEP * math.sqrt(2)]
BEND_COST = 200.0
MAX_EXPAND = 3_000_000
SIMPLE_BEND = 200.0


def rot_size(w, h, rot):
    return (h, w) if int(round(rot or 0)) % 180 == 90 else (w, h)


def pad_box(pad):
    sh = pad['shape']
    kind = sh[0]
    w, h = float(sh[1]), float(sh[2])
    corner = float(sh[3]) if len(sh) > 3 else 0.0
    w, h = rot_size(w, h, pad.get('rotation') or 0)
    return pad['x'], pad['y'], w, h, kind, corner


def cells_bbox(x0, x1, y0, y1):
    ix0 = max(0, int(math.floor(x0 / STEP)))
    ix1 = min(NX - 1, int(math.ceil(x1 / STEP)))
    iy0 = max(0, int(math.floor(y0 / STEP)))
    iy1 = min(NY - 1, int(math.ceil(y1 / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return None
    return ix0, ix1, iy0, iy1


def mark_pad(mask, netarr, pad, inflate, nid):
    cx, cy, w, h, kind, corner = pad_box(pad)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = cells_bbox(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs - cx, ys - cy)
    if kind == 'ELLIPSE':
        a, b = W / 2.0, H / 2.0
        inside = (X / a) ** 2 + (Y / b) ** 2 <= 1.0
    elif kind == 'OVAL':
        if W >= H:
            r = H / 2.0
            seg = (W - H) / 2.0
            dx = np.clip(np.abs(X) - seg, 0, None)
            inside = dx ** 2 + Y ** 2 <= r * r
        else:
            r = W / 2.0
            seg = (H - W) / 2.0
            dy = np.clip(np.abs(Y) - seg, 0, None)
            inside = X ** 2 + dy ** 2 <= r * r
    else:
        inside = (np.abs(X) <= W / 2.0) & (np.abs(Y) <= H / 2.0)
    mask[iy0:iy1 + 1, ix0:ix1 + 1] |= inside
    if netarr is not None:
        netarr[iy0:iy1 + 1, ix0:ix1 + 1][inside] = nid


def raster_seg(mask, netarr, x1, y1, x2, y2, inflate, nid):
    bb = cells_bbox(min(x1, x2) - inflate, max(x1, x2) + inflate,
                    min(y1, y2) - inflate, max(y1, y2) + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-9:
        d = np.hypot(X - x1, Y - y1)
    else:
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
        d = np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))
    inside = d <= inflate
    mask[iy0:iy1 + 1, ix0:ix1 + 1] |= inside
    if netarr is not None:
        netarr[iy0:iy1 + 1, ix0:ix1 + 1][inside] = nid


class Model:
    def __init__(self, path):
        d = json.load(io.open(path, encoding='utf-8'))
        self.raw = d
        self.comps = d['components']
        self.nets = defaultdict(list)
        self.pads = []
        net_id = {'': 0}
        self.net_names = ['', ]
        for c in self.comps:
            for p in c.get('pads', []):
                n = p.get('net') or ''
                if n not in net_id:
                    net_id[n] = len(self.net_names)
                    self.net_names.append(n)
                self.pads.append(dict(des=c['designator'], pad=p['padNumber'], net=n,
                                      nid=net_id[n], x=p['x'], y=p['y'], layer=p['layer'],
                                      shape=p['shape'], rotation=p.get('rotation') or 0,
                                      comp_layer=c['layer'], bbox=c['bbox']))
                if n:
                    self.nets[n].append(self.pads[-1])
        self.net_id = net_id

    def cls(self, n):
        des = {p['des'].rstrip('0123456789') for p in self.nets[n]}
        if des <= {'LED', 'Q', 'R'}:
            return 'LED'
        if 'J' in des:
            return 'J1'
        return 'IC'


def build_masks(model):
    pad_block = np.zeros((NL, NY, NX), dtype=bool)
    pad_net = np.full((NL, NY, NX), -99, dtype=np.int16)
    for p in model.pads:
        if p['layer'] == 12:
            targets = range(NL)
        elif p['layer'] in (1, 2):
            targets = [LIDX[p['layer']]]
        else:
            continue
        for li in targets:
            mark_pad(pad_block[li], pad_net[li], p, PAD_INFLATE, p['nid'])
    xs = np.arange(NX) * STEP
    ys = np.arange(NY) * STEP
    edge = ((xs[None, :] < EDGE_INFLATE) | (xs[None, :] > BOARD_W - EDGE_INFLATE) |
            (ys[:, None] < EDGE_INFLATE) | (ys[:, None] > BOARD_H - EDGE_INFLATE))
    return pad_block, pad_net, edge


def mst_edges(pins):
    n = len(pins)
    if n <= 1:
        return []
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            dx = abs(pins[i]['x'] - pins[j]['x'])
            dy = abs(pins[i]['y'] - pins[j]['y'])
            d = max(dx, dy) + 0.4142 * min(dx, dy)
            edges.append((d, i, j))
    edges.sort()
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    out = []
    for d, i, j in edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj
            out.append((i, j, d))
    out.sort(key=lambda t: t[2])
    return out


def octile(ax, ay, bx, by):
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return (max(dx, dy) + 0.41421356 * min(dx, dy))


def seg_clear(ok, x1, y1, x2, y2):
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(math.ceil(L / (STEP * 0.5))))
    for k in range(n + 1):
        t = k / n
        x = x1 + t * (x2 - x1)
        y = y1 + t * (y2 - y1)
        ix = int(round(x / STEP))
        iy = int(round(y / STEP))
        if ix < 0 or ix >= NX or iy < 0 or iy >= NY:
            return False
        if not ok[iy, ix]:
            return False
    return True


def simple_candidates(sx, sy, gx, gy):
    """Return list of vertex paths (list of (x,y)) for 0/1/2-bend H/V/45 routes."""
    dx, dy = gx - sx, gy - sy
    adx, ady = abs(dx), abs(dy)
    ux = 0 if dx == 0 else (1 if dx > 0 else -1)
    uy = 0 if dy == 0 else (1 if dy > 0 else -1)
    cands = []
    # straight
    if adx == 0 or ady == 0 or adx == ady:
        cands.append([(sx, sy), (gx, gy)])
    # orthogonal L
    if adx > 1e-9 and ady > 1e-9:
        cands.append([(sx, sy), (gx, sy), (gx, gy)])
        cands.append([(sx, sy), (sx, gy), (gx, gy)])
        # 45 then straight / straight then 45
        if ux and uy:
            # diagonal until x aligns (needs adx <= ady)
            if adx <= ady + 1e-9:
                cands.append([(sx, sy), (gx, sy + uy * adx), (gx, gy)])
            # diagonal until y aligns (needs ady <= adx)
            if ady <= adx + 1e-9:
                cands.append([(sx, sy), (sx + ux * ady, gy), (gx, gy)])
        # 4-segment Z with a 45 middle, two symmetric variants
        if ux and uy and adx > 1e-9 and ady > 1e-9:
            k = min(adx, ady) / 2.0
            if adx > ady:
                # H - 45 - H
                cands.append([(sx, sy), (sx + ux * (adx - k), sy),
                              (gx, sy + uy * k), (gx, gy)])
            else:
                # V - 45 - V
                cands.append([(sx, sy), (sx, sy + uy * (ady - k)),
                              (sx + ux * k, gy), (gx, gy)])
    # de-dup
    out = []
    seen = set()
    for c in cands:
        key = tuple((round(x, 3), round(y, 3)) for x, y in c)
        if key in seen:
            continue
        seen.add(key)
        # every segment must be H/V/45
        ok45 = True
        for k in range(len(c) - 1):
            ddx = abs(c[k + 1][0] - c[k][0])
            ddy = abs(c[k + 1][1] - c[k][1])
            if not (ddx < 1e-6 or ddy < 1e-6 or abs(ddx - ddy) < 1e-3):
                ok45 = False
                break
        if ok45:
            out.append(c)
    return out


def astar(ok, sx, sy, gx, gy, bend_cost=BEND_COST, max_expand=MAX_EXPAND):
    six = int(round(sx / STEP)); siy = int(round(sy / STEP))
    gix = int(round(gx / STEP)); giy = int(round(gy / STEP))
    if not (0 <= six < NX and 0 <= siy < NY and 0 <= gix < NX and 0 <= giy < NY):
        return None
    if not ok[siy, six] or not ok[giy, gix]:
        return None
    s_idx = siy * NX + six
    g_idx = giy * NX + gix
    if s_idx == g_idx:
        return [(six, siy)]

    INF = float('inf')
    g = {}
    par = {}
    h0 = octile(six, siy, gix, giy) * STEP
    pq = [(h0, 0.0, s_idx, 8)]
    g[(s_idx, 8)] = 0.0
    exp = 0
    best = None
    while pq:
        f, gc, idx, pdir = heapq.heappop(pq)
        if g.get((idx, pdir), INF) < gc:
            continue
        exp += 1
        if exp > max_expand:
            return None
        if idx == g_idx:
            best = (idx, pdir)
            break
        iy, ix = divmod(idx, NX)
        for di, ((dx, dy), dc) in enumerate(zip(DIRS, DIR_COST)):
            nx, ny = ix + dx, iy + dy
            if nx < 0 or nx >= NX or ny < 0 or ny >= NY:
                continue
            if not ok[ny, nx]:
                continue
            ng = gc + dc
            if pdir != 8 and pdir != di:
                ng += bend_cost
            key = (ny * NX + nx, di)
            if ng < g.get(key, INF):
                g[key] = ng
                par[key] = (idx, pdir)
                hh = octile(nx, ny, gix, giy) * STEP
                heapq.heappush(pq, (ng + hh, ng, ny * NX + nx, di))
    if best is None:
        return None
    path = []
    cur = best
    while cur is not None:
        idx, di = cur
        iy, ix = divmod(idx, NX)
        path.append((ix, iy))
        cur = par.get(cur)
    path.reverse()
    return path


def simplify(path):
    if not path:
        return []
    out = [path[0]]
    for k in range(1, len(path) - 1):
        x0, y0 = out[-1]
        x1, y1 = path[k]
        x2, y2 = path[k + 1]
        if (x0, y0) == (x1, y1):
            continue
        d1 = (x1 - x0, y1 - y0)
        d2 = (x2 - x1, y2 - y1)
        cross = d1[0] * d2[1] - d1[1] * d2[0]
        dot = d1[0] * d2[0] + d1[1] * d2[1]
        if cross == 0 and dot > 0:
            continue
        out.append((x1, y1))
    out.append(path[-1])
    res = []
    for p in out:
        if not res or res[-1] != p:
            res.append(p)
    return res


def seg_list(pts):
    return [(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1])
            for k in range(len(pts) - 1) if pts[k] != pts[k + 1]]


def score_path(pts):
    segs = seg_list(pts)
    length = sum(math.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2 in segs)
    bends = max(0, len(segs) - 1)
    return length + SIMPLE_BEND * bends, length, bends


def ok_layer(R, nid, li):
    ok = (~R['pad_block'][li] | (R['pad_net'][li] == nid))
    ok &= (~R['trk'][li] | (R['trk_net'][li] == nid))
    ok &= ~R['edge']
    return ok


def try_edge(model, R, nid, pa, pb, candidates, usage, log):
    sx, sy = pa['x'], pa['y']
    gx, gy = pb['x'], pb['y']
    best = None
    # 1) simple paths
    raw = simple_candidates(sx, sy, gx, gy)
    for li in candidates:
        ok = ok_layer(R, nid, li)
        for pts in raw:
            good = True
            for (x1, y1, x2, y2) in seg_list(pts):
                if not seg_clear(ok, x1, y1, x2, y2):
                    good = False
                    break
            if not good:
                continue
            sc, length, bends = score_path(pts)
            cand = dict(layer=li, layer_id=LAYERS[li], pts=pts, segs=seg_list(pts),
                        length=length, bends=bends, score=sc, how='simple')
            if best is None or cand['score'] < best['score']:
                best = cand
    if best is not None:
        li = best['layer']
        for (x1, y1, x2, y2) in best['segs']:
            raster_seg(R['trk'][li], R['trk_net'][li], x1, y1, x2, y2, TRACK_INFLATE, nid)
        usage[li] += best['length']
        log(f'    L{best["layer_id"]} simple {best["bends"]}b {best["length"]:.0f}mil')
        return best
    # 2) maze fallback
    for li in candidates:
        ok = ok_layer(R, nid, li)
        t0 = time.time()
        path = astar(ok, sx, sy, gx, gy)
        if path is None:
            log(f'    L{LAYERS[li]}: no path ({time.time()-t0:.1f}s)')
            continue
        verts = simplify(path)
        pts = [(ix * STEP, iy * STEP) for ix, iy in verts]
        pts[0] = (sx, sy)
        pts[-1] = (gx, gy)
        segs = seg_list(pts)
        length = sum(math.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2 in segs)
        cand = dict(layer=li, layer_id=LAYERS[li], pts=pts, segs=segs,
                    length=length, bends=max(0, len(segs) - 1), score=length, how='astar')
        for (x1, y1, x2, y2) in segs:
            raster_seg(R['trk'][li], R['trk_net'][li], x1, y1, x2, y2, TRACK_INFLATE, nid)
        usage[li] += length
        log(f'    L{LAYERS[li]} astar {cand["bends"]}b {length:.0f}mil ({time.time()-t0:.1f}s)')
        return cand
    return None


def net_span(pins):
    xs = [p['x'] for p in pins]
    ys = [p['y'] for p in pins]
    return math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='.work_b04r_route_20261202/b1_dump.json')
    ap.add_argument('--out', default='.work_b04r_route_20261202/plan_v2.json')
    ap.add_argument('--report', default='.work_b04r_route_20261202/plan_v2_report.json')
    args = ap.parse_args()

    t0 = time.time()
    model = Model(args.model)
    log = lambda s: print(s, flush=True)
    log(f'[model] comps={len(model.comps)} pads={len(model.pads)} nets={len(model.nets)}')

    pad_block, pad_net, edge = build_masks(model)
    log(f'[grid] {NX}x{NY} x{NL}  build {time.time()-t0:.1f}s')

    POWER = {'GND', '+5V', '+VLED'}
    routable = []
    skipped = {}
    for n, pins in model.nets.items():
        if n in POWER:
            skipped[n] = 'power-pour'
            continue
        if n == '' or n.startswith('UNCONNECTED-'):
            skipped[n] = 'no-net'
            continue
        if len(pins) < 2:
            skipped[n] = 'single-pad'
            continue
        routable.append(n)

    prio = {'IC': 0, 'J1': 1, 'LED': 2}
    def key(n):
        pins = model.nets[n]
        return (prio[model.cls(n)], net_span(pins), -len(pins), n)  # short first
    routable.sort(key=key)
    log(f'[order] routable={len(routable)} skipped={len(skipped)}')

    R = dict(pad_block=pad_block, pad_net=pad_net,
             trk=np.zeros((NL, NY, NX), dtype=bool),
             trk_net=np.full((NL, NY, NX), -99, dtype=np.int16),
             edge=edge)
    usage = [0.0] * NL
    plan = []
    report = {'nets': {}, 'failed': {}, 'skipped': skipped, 'usage': {}}

    for ni, n in enumerate(routable):
        pins = model.nets[n]
        nid = model.net_id[n]
        cls = model.cls(n)
        span = net_span(pins)
        edges = mst_edges(pins)
        log(f'[{ni+1}/{len(routable)}] {cls} {n}  pins={len(pins)} span={span:.0f} edges={len(edges)}')
        allsegs = []
        failed = False
        for (a, b, d) in edges:
            pa, pb = pins[a], pins[b]
            # Per-edge layer choice: an SMD endpoint forces its own layer;
            # TH<->TH edges are free to use any of the six signal layers.
            need = {p['layer'] for p in (pa, pb) if p['layer'] in (1, 2)}
            if need:
                cand = [LIDX[L] for L in sorted(need)]
            else:
                inner = [LIDX[L] for L in (15, 16, 17, 18)]
                outer = [LIDX[L] for L in (1, 2)]
                pool = outer + inner if d < 350 else inner + outer
                cand = sorted(pool, key=lambda li: (usage[li], li))
            res = try_edge(model, R, nid, pa, pb, cand, usage, log)
            if res is None:
                failed = True
                log(f'    FAILED edge {pa["des"]}.{pa["pad"]} -> {pb["des"]}.{pb["pad"]}')
                break
            for (x1, y1, x2, y2) in res['segs']:
                allsegs.append(dict(Layer=res['layer'], X1=round(x1, 3), Y1=round(y1, 3),
                                    X2=round(x2, 3), Y2=round(y2, 3)))
        if failed:
            report['failed'][n] = 'no path'
            plan.append(dict(net=n, width=TRACK_W, lines=[], vias=[], failed=True))
        else:
            plan.append(dict(net=n, width=TRACK_W, lines=allsegs, vias=[], failed=False))
            report['nets'][n] = dict(cls=cls, pins=len(pins), segs=len(allsegs),
                                     length=sum(math.hypot(s['X2']-s['X1'], s['Y2']-s['Y1']) for s in allsegs),
                                     layers=sorted({s['Layer'] for s in allsegs}))
        if (ni + 1) % 10 == 0:
            log(f'  -- progress {ni+1}/{len(routable)} elapsed={time.time()-t0:.0f}s')

    report['usage'] = {str(LAYERS[i]): round(usage[i], 1) for i in range(NL)}
    report['summary'] = dict(routed=len(report['nets']), failed=len(report['failed']),
                             lines=sum(len(p['lines']) for p in plan),
                             vias=0, elapsed=round(time.time()-t0, 1))
    with io.open(args.out, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False)
    with io.open(args.report, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    log(f'[done] routed={len(report["nets"])} failed={len(report["failed"])} '
        f'lines={report["summary"]["lines"]} time={time.time()-t0:.0f}s')
    log(f'[usage] {report["usage"]}')
    for n in report['failed']:
        log('  FAILED:', n)


if __name__ == '__main__':
    main()
