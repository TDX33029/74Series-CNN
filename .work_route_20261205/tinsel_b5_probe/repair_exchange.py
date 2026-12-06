# -*- coding: utf-8 -*-
"""v9: simultaneous multi-sacrifice exchange.

Measured openers on plan_C (145 routed, 4 failed):
  FC_BM7  -> opening by ripping FC_BM9 (8 via cells)
  FC_BM5  -> opening by ripping FC_BM9 (8 via cells)
  DATA0   -> opening by ripping FC_PSUM0 (368 via cells)
Each opener alone is a 1-for-1 exchange (target in, sacrifice out), so the net
count never rises.  This script opens BOTH holes at once, routes all three
targets into the freed space, then puts the two sacrifices back -- which needs
only 2 of 3 slots to work for a net gain.

Empty-board capacity check for the 26 bottom-only nets gave 24/26, so 2
unroutable is the geometric floor for this strip; the board currently runs 22.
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

TARGETS = [P + 'FC_BM7', P + 'FC_BM5', 'DATA0']
SACRIFICE = [P + 'FC_BM9', P + 'FC_PSUM0']
# try several target/sacrifice orders; keep the best board
VARIANTS = [
    dict(name='t_short', torder='short', sorder='long'),
    dict(name='t_BM5first', torder='manual', sorder='long',
         manual=[P + 'FC_BM5', P + 'FC_BM7', 'DATA0']),
    dict(name='t_D0first', torder='manual', sorder='long',
         manual=['DATA0', P + 'FC_BM5', P + 'FC_BM7']),
]

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]


def main():
    t0 = time.time()
    mm = R.Model(DUMP)
    base = json.load(open(IN_PLAN, encoding='utf-8'))
    plan_order = [e['net'] for e in base]
    pristine = {}
    for e in base:
        pristine[e['net']] = dict(
            segs=[(s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2']) for s in e['lines']],
            vias=[(float(v[0]), float(v[1])) for v in (e.get('vias') or [])])
    state = {n: dict(segs=list(pristine[n]['segs']), vias=list(pristine[n]['vias']))
             for n in plan_order}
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

    best = routed_count()
    best_state = {n: dict(segs=list(state[n]['segs']), vias=list(state[n]['vias']))
                  for n in plan_order}
    print('baseline routed=%d' % best, flush=True)

    log = []
    for v in VARIANTS:
        # reset
        for n in plan_order:
            state[n] = dict(segs=list(pristine[n]['segs']),
                            vias=list(pristine[n]['vias']))
        build_ok = True
        if v['torder'] == 'manual':
            torder = [n for n in v['manual'] if not state[n]['segs']]
        else:
            torder = sorted([n for n in TARGETS if not state[n]['segs']],
                            key=lambda y: R.net_span(mm.nets[y]))
        sac = [n for n in SACRIFICE if state[n]['segs']]
        if not torder:
            continue
        before = routed_count()
        for n in sac:
            state[n] = dict(segs=[], vias=[])
        rebuild()
        print('=== %s  before=%d  ripped=%s' % (v['name'], before,
                                                [x.split('/')[-1] for x in sac]), flush=True)
        nt = time.time()
        ok = []
        for n in torder:
            segs, vias = route_net(n)
            if segs is None:
                print('  target %-10s FAIL' % n.split('/')[-1], flush=True)
            else:
                commit(n, segs, vias)
                ok.append(n)
                print('  target %-10s OK %d segs %d vias'
                      % (n.split('/')[-1], len(segs), len(vias)), flush=True)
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
        print('  RESULT %d -> %d  targets %d/%d  sacrifice %d/%d  (%.0fs)'
              % (before, after, len(ok), len(torder), len(back), len(sac),
                 time.time() - nt), flush=True)
        log.append(dict(variant=v['name'], before=before, after=after,
                        targets=ok, sacrifice_restored=back,
                        secs=round(time.time() - t0, 1)))
        if after > best:
            best = after
            best_state = {n: dict(segs=list(state[n]['segs']),
                                  vias=list(state[n]['vias'])) for n in plan_order}
            print('  *** NEW BEST %d ***' % best, flush=True)
            emit('C9_' + v['name'])

    for n in plan_order:
        state[n] = dict(segs=list(best_state[n]['segs']),
                        vias=list(best_state[n]['vias']))
    rebuild()
    emit('C9_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(baseline=pristine and sum(1 for n in plan_order
                                             if pristine[n]['segs']),
                   best=best, variants=log, failed=failed,
                   elapsed=round(time.time() - t0, 1)),
              open(os.path.join(OUTDIR, 'repair_v9_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE best=%d failed=%d %.0fs' % (best, len(failed), time.time() - t0),
          flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
