# -*- coding: utf-8 -*-
"""v6: solve the whole bottom-strip group at once.

The five nets still failing are all "bottom-only": both pads sit on the bottom
connector pair (J3 on L1 / J4 on L2, rows y=95 and y=316).  They must place a
via in the 110-mil band between the two pad rows, and that band is shared by
every bottom escape -- so the strip as a whole is the bottleneck, not any single
net.

There are 25 bottom-only nets on this board.  Rip all of them, then route the
group in a given order and see how many fit.  Any order that beats the current
routed count is kept; the best of several orders wins.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_best_C1.json')

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]
YMAX = float(os.environ.get('YMAX', '500'))
ORDERS = os.environ.get('ORDERS', 'short,long,hardfirst,interleave').split(',')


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

    # bottom-only nets = every pad below the bottom connector band
    group = []
    for n in plan_order:
        pins = mm.nets.get(n) or []
        if len(pins) < 2:
            continue
        if all(p['y'] <= YMAX for p in pins):
            group.append(n)
    hard = [n for n in group if not state[n]['segs']]
    print('group=%d bottom-only nets, %d currently failed' % (len(group), len(hard)),
          flush=True)
    print('  failed:', [x.split('/')[-1] for x in hard], flush=True)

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

    baseline = routed_count()
    best_overall = baseline
    best_state = {n: dict(segs=list(state[n]['segs']), vias=list(state[n]['vias']))
                  for n in plan_order}
    print('baseline routed=%d' % baseline, flush=True)

    span = {n: R.net_span(mm.nets[n]) for n in group}
    orders = {}
    orders['short'] = sorted(group, key=lambda n: span[n])
    orders['long'] = sorted(group, key=lambda n: -span[n])
    orders['hardfirst'] = sorted(group, key=lambda n: (0 if n in hard else 1, span[n]))
    il = []
    s = sorted(group, key=lambda n: span[n])
    while s:
        il.append(s.pop(0))
        if s:
            il.append(s.pop())
    orders['interleave'] = il

    log = []
    for name in ORDERS:
        order = orders.get(name)
        if not order:
            continue
        # reset to baseline, then clear the whole group
        for n in plan_order:
            state[n] = dict(segs=list(best_state[n]['segs']),
                            vias=list(best_state[n]['vias']))
        for n in group:
            state[n] = dict(segs=[], vias=[])
        rebuild()
        nt = time.time()
        ok = []
        for n in order:
            segs, vias = route_net(n)
            if segs is None:
                continue
            commit(n, segs, vias)
            ok.append(n)
        got = routed_count()
        miss = [x for x in group if not state[x]['segs']]
        print('[%s] group %d/%d routed, board %d -> %d  miss=%s  (%.0fs)'
              % (name, len(ok), len(group), baseline, got,
                 [x.split('/')[-1] for x in miss], time.time() - nt), flush=True)
        log.append(dict(order=name, group_ok=len(ok), board=got, miss=miss,
                        secs=round(time.time() - nt, 1)))
        if got > best_overall:
            best_overall = got
            best_state = {n: dict(segs=list(state[n]['segs']),
                                  vias=list(state[n]['vias'])) for n in plan_order}
            print('  *** new best %d ***' % got, flush=True)
            emit('C6_%s' % name)
        elif got == best_overall:
            print('  tie, keep earlier best', flush=True)

    # restore best and emit
    for n in plan_order:
        state[n] = dict(segs=list(best_state[n]['segs']),
                        vias=list(best_state[n]['vias']))
    rebuild()
    emit('C6_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(baseline=baseline, best=best_overall, orders=log,
                   elapsed=round(time.time() - t0, 1), failed=failed),
              open(os.path.join(OUTDIR, 'repair_v6_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE best_routed=%d failed=%d elapsed=%.0fs'
          % (best_overall, len(failed), time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
