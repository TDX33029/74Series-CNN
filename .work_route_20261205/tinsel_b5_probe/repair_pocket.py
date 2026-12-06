# -*- coding: utf-8 -*-
"""v2: pocket-wall rip for the connector-escape nets of B08A_FC1_b5.

The five nets still failing after run C are all sealed inside a small "pocket":
the free component containing the connector pad is bounded by the tracks and
vias of ~10 other nets (verified with scipy.ndimage.label on the router masks).
Ripping one or two nets is useless -- a single via seals all six layers.

So this script rips the WHOLE wall of the pocket (every net that contributes a
track on the pad's layer or a via inside the ring), routes the group of target
nets into the freed space, then reroutes the ripped nets.  Accept only when the
total routed-net count strictly increases, otherwise roll back.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R
import numpy as np
from scipy import ndimage

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_best_C1.json')

GROUPS = [
    ['/B08_S09_FC1/FC_BM9', '/B08_S09_FC1/FC_BM7', '/B08_S09_FC1/FC_BM5'],
    ['/B08_S09_FC1/FC_SHIFT_EN', 'DATA0'],
]

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]
DEADLINE = time.time() + float(os.environ.get('BUDGET', '1500'))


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

    def commit(n, segs, vias):
        state[n] = dict(segs=list(segs), vias=list(vias))
        k = mm.net_id[n]
        for (li, x1, y1, x2, y2) in segs:
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2, R.TRACK_INFLATE, k)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, k)
        for (x, y) in vias:
            R.mark_via(m, x, y, k)

    def route_net(n):
        nid = mm.net_id[n]
        pins = mm.nets[n]
        edges = [(pins[a], pins[b], d) for a, b, d in R.mst_edges(pins)]
        segs, vias = [], []
        for pa, pb, d in edges:
            res = None
            for cap in CAPS:
                R.ROUTE_LIMIT = cap
                res = R.route_edge(mm, m, nid, pa, pb, lambda s: None)
                if res is not None:
                    break
            if res is None:
                return None, None
            segs.extend(res[0])
            vias.extend(res[1])
        return segs, vias

    def routed_count():
        return sum(1 for n in state if state[n]['segs'] or state[n]['vias'])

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

    def wall_of(n, m_now):
        """nets (with copper) that seal every pocket containing one of n's pads."""
        found = set()
        nid = mm.net_id[n]
        ok, _vok = R.build_ok(m_now, nid)
        for pad in mm.nets[n]:
            if pad['layer'] == 12:
                lis = range(R.NL)
            elif pad['layer'] in (1, 2):
                lis = [R.LIDX[pad['layer']]]
            else:
                continue
            six = int(round(pad['x'] / R.STEP))
            siy = int(round(pad['y'] / R.STEP))
            for li in lis:
                lab, _num = ndimage.label(ok[li])
                c = lab[siy, six]
                if c == 0:
                    continue
                comp = (lab == c)
                ring = ndimage.binary_dilation(comp, iterations=3) & ~comp
                ys, xs = np.nonzero(ring)
                for iy, ix in zip(ys, xs):
                    for arr, pre in ((m_now['trk_net'][li], ''),):
                        k = arr[iy, ix]
                        if k not in (-99, nid) and k is not None and k >= 0:
                            found.add(mm.net_names[int(k)])
                    k = m_now['via_net'][iy, ix]
                    if k not in (-99, nid) and k is not None and k >= 0:
                        found.add('VIA|' + mm.net_names[int(k)])
        vianets = {x[4:] for x in found if x.startswith('VIA|')}
        tracknets = {x for x in found if not x.startswith('VIA|')}
        return {x for x in (vianets | tracknets)
                if x and x in state and state[x]['segs']}

    rebuild()
    results = []
    for g in GROUPS:
        pend = [n for n in g if n in state and not state[n]['segs']]
        if not pend:
            print('[group] %s already routed' % g, flush=True)
            continue
        if time.time() > DEADLINE:
            print('[group] budget exhausted', flush=True)
            break
        print('=== group %s  (routed=%d)' % (pend, routed_count()), flush=True)
        walls = set()
        for n in pend:
            w = wall_of(n, m)
            print('  wall(%s) = %s' % (n.split('/')[-1], sorted(w)), flush=True)
            walls |= w
        walls -= set(pend)
        walls = sorted(x for x in walls if state[x]['segs'])
        print('  RIP SET (%d): %s' % (len(walls), walls), flush=True)

        snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                for x in list(walls) + pend}
        before = routed_count()
        for x in walls:
            state[x] = dict(segs=[], vias=[])
        rebuild()
        # route the pocket nets first, easiest (shorter span) first
        ok_targets = []
        for n in sorted(pend, key=lambda x: R.net_span(mm.nets[x])):
            segs, vias = route_net(n)
            if segs is None:
                print('  target %s STILL SEALED' % n.split('/')[-1], flush=True)
            else:
                commit(n, segs, vias)
                ok_targets.append(n)
                print('  target %s OK %d segs %d vias' % (n.split('/')[-1],
                                                         len(segs), len(vias)), flush=True)
        if not ok_targets:
            for x, s in snap.items():
                state[x] = s
            rebuild()
            print('  rollback (no target routed) routed=%d' % routed_count(), flush=True)
            continue
        # reroute the ripped nets: shortest span first, 2 passes
        lost = list(walls)
        for attempt in range(2):
            still = []
            for n in sorted(lost, key=lambda x: R.net_span(mm.nets[x])):
                segs, vias = route_net(n)
                if segs is None:
                    still.append(n)
                else:
                    commit(n, segs, vias)
            lost = still
            print('  reroute pass%d: %d/%d back, lost=%s (%d)'
                  % (attempt, len(walls) - len(lost), len(walls),
                     [x.split('/')[-1] for x in lost], len(lost)), flush=True)
            if not lost:
                break
        after = routed_count()
        print('  RESULT routed %d -> %d  (gain %d, lost %d)'
              % (before, after, after - before, len(lost)), flush=True)
        results.append(dict(group=pend, ripped=walls, targets_ok=ok_targets,
                            lost=lost, before=before, after=after,
                            secs=round(time.time() - t0, 1)))
        emit('C2_' + '_'.join(x.split('/')[-1] for x in ok_targets))
        if after <= before:
            print('  -> no net gain, rollback', flush=True)
            for x, s in snap.items():
                state[x] = s
            rebuild()
            print('  restored routed=%d' % routed_count(), flush=True)

    emit('C2_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(results=results, elapsed=round(time.time() - t0, 1),
                   routed=routed_count(), failed=failed),
              open(os.path.join(OUTDIR, 'repair_v2_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d elapsed=%.0fs'
          % (routed_count(), len(failed), time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
