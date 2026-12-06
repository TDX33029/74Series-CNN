# -*- coding: utf-8 -*-
"""v7: break the wall at its single weak point.

The component-intersection analysis (via-capable cells shared by the L1 pocket
of pad A and the L2 pocket of pad B) gives an exact criterion: a net can only be
finished when its two pad pockets overlap on at least one legal via cell.

Measured on plan_best_C1 (each rip set rebuilt from scratch, all other 148 nets
kept):

  FC_BM9 / FC_BM7 / FC_BM5 : overlap = 0 normally, but ripping ONLY
                             FC_BM14 makes it 8 cells  -> one net opens all
                             three pockets at once.
  FC_SHIFT_EN              : overlap = 0 for every single and every pair in its
                             13-net candidate wall -> no local move helps.

So this script rips exactly FC_BM14, routes the three BM nets, then tries to put
FC_BM14 back (a 651-mil TH-to-J4 edge, cheap).  Accept only if net count rises.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_best_C1.json')
P = '/B08_S09_FC1/'
TARGETS = [P + 'FC_BM9', P + 'FC_BM7', P + 'FC_BM5']
SACRIFICE = [P + 'FC_BM14']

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
    before = routed_count()
    print('baseline routed=%d' % before, flush=True)
    snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
            for x in TARGETS + SACRIFICE}
    for x in SACRIFICE:
        state[x] = dict(segs=[], vias=[])
    rebuild()
    print('ripped sacrifice: %s' % [x.split('/')[-1] for x in SACRIFICE], flush=True)
    ok = []
    for n in TARGETS:
        nt = time.time()
        segs, vias = route_net(n)
        if segs is None:
            print('  target %-10s FAIL %.0fs' % (n.split('/')[-1], time.time() - nt),
                  flush=True)
        else:
            commit(n, segs, vias)
            ok.append(n)
            print('  target %-10s OK %d segs %d vias %.0fs'
                  % (n.split('/')[-1], len(segs), len(vias), time.time() - nt), flush=True)
    restored = []
    for n in SACRIFICE:
        segs, vias = route_net(n)
        if segs is None:
            print('  sacrifice %-10s could NOT be restored' % n.split('/')[-1], flush=True)
        else:
            commit(n, segs, vias)
            restored.append(n)
            print('  sacrifice %-10s restored (%d segs %d vias)'
                  % (n.split('/')[-1], len(segs), len(vias)), flush=True)
    after = routed_count()
    print('RESULT routed %d -> %d  targets %d/%d  sacrifice back %d/%d'
          % (before, after, len(ok), len(TARGETS), len(restored), len(SACRIFICE)),
          flush=True)
    emit('C7_break')
    if after <= before:
        print('  no net gain -> rollback', flush=True)
        for x, s in snap.items():
            state[x] = s
        rebuild()
        emit('C7_final')
        print('restored routed=%d' % routed_count(), flush=True)
    else:
        print('  ACCEPTED routed=%d' % after, flush=True)
        emit('C7_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(before=before, after=routed_count(), targets=ok,
                   sacrifice_restored=restored, failed=failed,
                   elapsed=round(time.time() - t0, 1)),
              open(os.path.join(OUTDIR, 'repair_v7_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
