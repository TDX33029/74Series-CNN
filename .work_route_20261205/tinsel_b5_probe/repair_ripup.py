# -*- coding: utf-8 -*-
"""Monotone rip-up repair for the 11 stubborn nets of B08A_FC1_b5.

Start from the A2 plan (149 nets, 11 failed).  For every target net:
  1) try to route it against the current copper (that net excluded);
  2) on failure, rip the nets that seal its pads (DEBUG_SEAL-diagnosed list,
     then blockers_near as fallback), route the target, reroute the ripped nets;
  3) accept only if the total routed-net count strictly increases, else rollback.

Never loses a net: any attempt that would drop a rerouted net is reverted.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R
import router_neg18 as N

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
os.makedirs(OUTDIR, exist_ok=True)

# rip proposals from the DEBUG_SEAL diagnostic (net -> nets sealing its pads)
RIP_HINT = {
    'DATA0': ['/B08_S09_FC1/FC_PSUM14', '/B08_S09_FC1/FC_S12_16',
              '/B08_S09_FC1/FC_PSUM15'],
    '/B08_S09_FC1/FC_BM9': ['/B08_S09_FC1/FC_BM13'],
    '/B08_S09_FC1/FC_BM7': ['/B08_S09_FC1/FC_BM11', '/B08_S09_FC1/FC_BM6',
                            '/B08_S09_FC1/FC_PSUM13'],
    '/B08_S09_FC1/FC_BM5': ['/B08_S09_FC1/FC_A_LOAD', '/B08_S09_FC1/FC_PSUM1'],
    '/B08_S09_FC1/FC_SHIFT_EN': ['/B08_S09_FC1/FC_PSUM12',
                                 '/B08_S09_FC1/FC_PSUM15',
                                 '/B08_S09_FC1/FC_S12_16', 'DATA7'],
}
# easiest first: the six that route against A2 copper with no rip at all
ORDER = ['DATA2', 'DATA6', 'DATA4', 'DATA5',
         '/B08_S09_FC1/FC_SUM8', '/B08_S17_FC1/FC_RQ_QVAL2',
         'DATA0', '/B08_S09_FC1/FC_BM9', '/B08_S09_FC1/FC_BM7',
         '/B08_S09_FC1/FC_BM5', '/B08_S09_FC1/FC_SHIFT_EN']

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]


def main():
    t0 = time.time()
    mm = R.Model(DUMP)
    base = json.load(open(os.path.join(ROOT, 'run_A2/plan_A2.json'), encoding='utf-8'))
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

    print('caps=%s w=%s  starting routed=%d'
          % (CAPS, R.ASTAR_W, routed_count()), flush=True)
    rebuild()
    results = []
    for n in ORDER:
        if n not in state:
            print('!! %s not in model' % n, flush=True)
            continue
        if state[n]['segs']:
            print('[%s] already routed, skip' % n, flush=True)
            continue
        nt = time.time()
        segs, vias = route_net(n)
        if segs is not None:
            commit(n, segs, vias)
            dt = time.time() - nt
            print('[%s] OK free  %d segs %d vias %.0fs  routed=%d'
                  % (n, len(segs), len(vias), dt, routed_count()), flush=True)
            results.append(dict(net=n, mode='free', ok=True, segs=len(segs),
                                vias=len(vias), secs=round(dt, 1)))
            emit('ck_' + n.split('/')[-1])
            continue

        hint = [x for x in RIP_HINT.get(n, [])
                if state.get(x, {}).get('segs') and x != n]
        if not hint:
            bl = set()
            for p in mm.nets[n]:
                bl |= set(N.blockers_near(m, mm, p, 55.0, mm.net_id[n], limit=12))
            hint = sorted(x for x in bl
                          if state.get(x, {}).get('segs') and x != n)
        print('[%s] FREE FAIL after %.0fs -> rip candidates %s'
              % (n, time.time() - nt, hint), flush=True)
        accepted = False
        for rip in (hint, hint[:2], hint[:1]):
            rip = [x for x in rip if state[x]['segs']]
            if not rip:
                continue
            snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                    for x in [n] + rip}
            before = routed_count()
            for x in rip:
                state[x] = dict(segs=[], vias=[])
            rebuild()
            segs, vias = route_net(n)
            if segs is None:
                for x, s in snap.items():
                    state[x] = s
                rebuild()
                print('  rip%s -> still no path' % rip, flush=True)
                continue
            commit(n, segs, vias)
            rip_ordered = sorted(rip, key=lambda x: R.net_span(mm.nets[x]))
            lost = []
            for x in rip_ordered:
                s2, v2 = route_net(x)
                if s2 is None:
                    lost.append(x)
                else:
                    commit(x, s2, v2)
            after = routed_count()
            print('  rip%s -> %s lost=%s routed %d -> %d %.0fs'
                  % (rip, 'OK' if not lost else 'PARTIAL', lost, before, after,
                     time.time() - nt), flush=True)
            if not lost and after > before:
                results.append(dict(net=n, mode='rip', ripped=rip, ok=True,
                                    segs=len(segs), vias=len(vias),
                                    secs=round(time.time() - nt, 1)))
                emit('ck_' + n.split('/')[-1])
                accepted = True
                break
            for x in [n] + rip:
                state[x] = snap[x]
            rebuild()
            print('  rollback (no net gain) routed=%d' % routed_count(), flush=True)
        if not accepted:
            results.append(dict(net=n, mode='rip', ok=False,
                                secs=round(time.time() - nt, 1)))
            print('[%s] STILL FAILED  routed=%d' % (n, routed_count()), flush=True)

    emit('C_raw')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(results=results, elapsed=round(time.time() - t0, 1),
                   routed=routed_count(), failed=failed),
              open(os.path.join(OUTDIR, 'repair_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d elapsed=%.0fs'
          % (routed_count(), len(failed), time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
