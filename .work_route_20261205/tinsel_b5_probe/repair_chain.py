# -*- coding: utf-8 -*-
"""v8: chain the wall-break openers.

Recomputing the via-capable pocket overlap on plan_C7_final (which already has
FC_BM9 routed) shows two clean single-net openers:

  FC_BM7 / FC_BM5 : overlap 0 -> 8 cells after ripping ONLY FC_BM9
  DATA0           : overlap 0 -> 368 cells after ripping ONLY FC_PSUM0
  FC_SHIFT_EN     : overlap 0 for all 148 single rips -> hard geometric seal

Plan: rip {FC_BM9}, route BM7 + BM5, then restore FC_BM9 (now one more net has
to share the strip, but it was already routable there once).  Then in a separate
step rip {FC_PSUM0}, route DATA0, restore FC_PSUM0.
Monotone: each step is kept only when the board's routed count rises.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_C.json')
P = '/B08_S09_FC1/'

STEPS = [
    dict(name='BM7_BM5', sacrifice=[P + 'FC_BM9'],
         targets=[P + 'FC_BM7', P + 'FC_BM5']),
    dict(name='DATA0', sacrifice=[P + 'FC_PSUM0'],
         targets=['DATA0']),
]

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]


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
        segs, vias = [], []
        for pa, pb, d in [(pins[a], pins[b], d) for a, b, d in R.mst_edges(pins)]:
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
        return sum(1 for n in plan_order if state[n]['segs'] or state[n]['vias'])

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

    rebuild()
    log = []
    for st in STEPS:
        before = routed_count()
        print('=== %s  before=%d' % (st['name'], before), flush=True)
        todo = [n for n in st['targets'] if not state[n]['segs']]
        if not todo:
            print('  targets already routed', flush=True)
            continue
        sac = [n for n in st['sacrifice'] if state[n]['segs']]
        snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                for x in todo + sac}
        for x in sac:
            state[x] = dict(segs=[], vias=[])
        rebuild()
        print('  ripped %s' % [x.split('/')[-1] for x in sac], flush=True)
        ok = []
        for n in sorted(todo, key=lambda y: R.net_span(mm.nets[y])):
            nt = time.time()
            segs, vias = route_net(n)
            if segs is None:
                print('  target %-10s FAIL %.0fs' % (n.split('/')[-1], time.time() - nt),
                      flush=True)
            else:
                commit(n, segs, vias)
                ok.append(n)
                print('  target %-10s OK %d segs %d vias %.0fs'
                      % (n.split('/')[-1], len(segs), len(vias), time.time() - nt),
                      flush=True)
        back = []
        for n in sac:
            segs, vias = route_net(n)
            if segs is None:
                print('  sacrifice %-10s NOT restored' % n.split('/')[-1], flush=True)
            else:
                commit(n, segs, vias)
                back.append(n)
                print('  sacrifice %-10s restored' % n.split('/')[-1], flush=True)
        after = routed_count()
        print('  RESULT %d -> %d  targets %d/%d  sacrifice back %d/%d'
              % (before, after, len(ok), len(todo), len(back), len(sac)), flush=True)
        log.append(dict(step=st['name'], before=before, after=after,
                        targets=ok, sacrifice_restored=back,
                        secs=round(time.time() - t0, 1)))
        emit('C8_' + st['name'])
        if after <= before:
            print('  no net gain -> rollback', flush=True)
            for x, s in snap.items():
                state[x] = s
            rebuild()
            print('  restored routed=%d' % routed_count(), flush=True)
        else:
            print('  ACCEPTED routed=%d' % after, flush=True)
            emit('C8_best')

    emit('C8_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(steps=log, elapsed=round(time.time() - t0, 1),
                   routed=routed_count(), failed=failed),
              open(os.path.join(OUTDIR, 'repair_v8_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d %.0fs' % (routed_count(), len(failed),
                                              time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
