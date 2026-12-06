# -*- coding: utf-8 -*-
"""v5: forced-via two-phase route for the four remaining bottom-strip nets.

All four remaining nets (FC_BM9 / FC_BM7 / FC_BM5 / FC_SHIFT_EN) are
"bottom-only" nets: one pad on J3 (L1) and one on J4 (L2), both at the bottom
connector.  They cannot be routed without a via, and the only place a via can
legally sit is the free band between the two connector pad rows
(y ~ 150..260).  That band carries every cross-board escape, so the via slot --
not the track channel -- is the scarce resource.

So instead of letting A* search for a via (it cannot: the pocket is sealed),
this script places the via by hand at a legal cell, marks it as the net's own
copper, and routes the two halves separately (pad A -> via on its layer, via on
the other layer -> pad B).  Monotone: a net is kept only if both halves route.
"""
import json, os, sys, math, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R
import numpy as np

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_best_C1.json')
TARGETS = ['/B08_S09_FC1/FC_BM9', '/B08_S09_FC1/FC_BM7',
           '/B08_S09_FC1/FC_BM5', '/B08_S09_FC1/FC_SHIFT_EN']

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]
YLO = float(os.environ.get('YLO', '150'))
YHI = float(os.environ.get('YHI', '262'))
NCAND = int(os.environ.get('NCAND', '60'))


def main():
    t0 = time.time()
    mm = R.Model(DUMP)
    base = json.load(open(IN_PLAN, encoding='utf-8'))
    plan_order = [e['net'] for e in base]
    state = {}
    for e in base:
        state[e['net']] = dict(
            segs=[(s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2']) for s in e['lines']],
            vias=[(float(v[0]), float(v[1])) for v in (e.get('vias') or [])])

    m = None

    def rebuild():
        nonlocal m
        m = R.build_masks(mm)
        for n, e in state.items():
            if not e['segs'] and not e['vias']:
                continue
            k = mm.net_id[n]
            for (li, x1, y1, x2, y2) in e['segs']:
                R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                             R.TRACK_INFLATE, k)
                R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                             R.VIA_TRK_INFLATE, k)
            for (x, y) in e['vias']:
                R.mark_via(m, x, y, k)
        return m

    def emit(tag):
        out = []
        for n in plan_order:
            e = state[n]
            if e['segs']:
                out.append(dict(net=n, width=6.0,
                                lines=[dict(Layer=li, X1=round(x1, 3), Y1=round(y1, 3),
                                            X2=round(x2, 3), Y2=round(y2, 3))
                                       for (li, x1, y1, x2, y2) in e['segs']],
                                vias=[[round(x, 3), round(y, 3)] for x, y in e['vias']],
                                failed=False))
            else:
                out.append(dict(net=n, width=6.0, lines=[], vias=[], failed=True))
        p = os.path.join(OUTDIR, 'plan_%s.json' % tag)
        json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        print('  [save] routed=%d failed=%d -> %s'
              % (sum(1 for e in out if not e['failed']),
                 sum(1 for e in out if e['failed']), p), flush=True)
        return p

    def route_pair(nid, p_from, p_to):
        """route pad->pad on the plan's masks (single edge)."""
        res = None
        for cap in CAPS:
            R.ROUTE_LIMIT = cap
            res = R.route_edge(mm, m, nid, p_from, p_to, lambda s: None)
            if res is not None:
                break
        return res

    rebuild()
    results = []
    for n in TARGETS:
        if n not in state:
            continue
        if state[n]['segs']:
            print('[%s] already routed' % n.split('/')[-1], flush=True)
            continue
        nid = mm.net_id[n]
        pins = mm.nets[n]
        pa, pb = pins[0], pins[1]
        la, lb = pa['layer'], pb['layer']
        if la not in (1, 2) or lb not in (1, 2) or la == lb:
            print('[%s] unexpected pad layers %s/%s, skip' % (n, la, lb), flush=True)
            continue
        ok, vok = R.build_ok(m, nid)
        # candidate via cells: legal for a via AND free on both pad layers
        ii, jj = np.nonzero(vok)
        cands = []
        for iy, ix in zip(ii, jj):
            y = iy * R.STEP
            x = ix * R.STEP
            if not (YLO <= y <= YHI):
                continue
            if not (ok[R.LIDX[la], iy, ix] and ok[R.LIDX[lb], iy, ix]):
                continue
            d = math.hypot(x - pa['x'], y - pa['y']) + math.hypot(x - pb['x'], y - pb['y'])
            cands.append((d, ix, iy))
        cands.sort()
        print('[%s] %d legal via cells in band, trying best %d'
              % (n.split('/')[-1], len(cands), min(NCAND, len(cands))), flush=True)
        done = False
        nt = time.time()
        for d, ix, iy in cands[:NCAND]:
            vx, vy = ix * R.STEP, iy * R.STEP
            snap = {n: dict(segs=list(state[n]['segs']), vias=list(state[n]['vias']))}
            fake_a = dict(pa)
            fake_a['x'], fake_a['y'] = vx, vy
            fake_a['layer'] = la
            r1 = route_pair(nid, pa, fake_a)
            if r1 is None:
                continue
            # temporarily commit half 1 so half 2 sees it
            segs1, vias1 = r1
            old = state[n]
            state[n] = dict(segs=list(segs1), vias=list(vias1))
            for (li, x1, y1, x2, y2) in segs1:
                R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                             R.TRACK_INFLATE, nid)
                R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                             R.VIA_TRK_INFLATE, nid)
            R.mark_via(m, vx, vy, nid)
            fake_b = dict(pb)
            fake_b['x'], fake_b['y'] = vx, vy
            fake_b['layer'] = lb
            r2 = route_pair(nid, fake_b, pb)
            if r2 is None:
                state[n] = old
                rebuild()
                continue
            segs2, vias2 = r2
            allsegs = list(segs1) + list(segs2)
            allvias = list(vias1) + list(vias2) + [(vx, vy)]
            state[n] = dict(segs=allsegs, vias=allvias)
            rebuild()
            print('  +++ %s routed via (%.0f,%.0f) detour %.0f mil  %d+%d segs  %.0fs'
                  % (n.split('/')[-1], vx, vy, d, len(segs1), len(segs2),
                     time.time() - nt), flush=True)
            done = True
            break
        if not done:
            print('[%s] all candidate vias exhausted' % n.split('/')[-1], flush=True)
        results.append(dict(net=n, ok=done, secs=round(time.time() - t0, 1)))
        emit('C5_' + n.split('/')[-1])

    emit('C5_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(results=results, elapsed=round(time.time() - t0, 1),
                   routed=sum(1 for n in plan_order if state[n]['segs']),
                   failed=failed),
              open(os.path.join(OUTDIR, 'repair_v5_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d elapsed=%.0fs'
          % (sum(1 for n in plan_order if state[n]['segs']), len(failed),
             time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
