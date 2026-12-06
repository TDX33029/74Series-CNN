# -*- coding: utf-8 -*-
"""v4: wholesale group re-route.

Ripping the pocket wall and rerouting each ripped net separately loses nets,
but the empty-board capacity probe showed that routing the WHOLE group
(targets + wall) in one short-first pass gets 17/19 -- more than before
(16 wall routed, 3 targets failed).  So: rip the wall, then route all group
members in a single order, and accept only a strict net gain.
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
GROUPS = [
    # BM trio shares one pocket at both ends
    dict(name='BM345',
         targets=[P + 'FC_BM9', P + 'FC_BM7', P + 'FC_BM5'],
         wall=[P + 'FC_ACCSUM_C3', P + 'FC_ACCSUM_C5', P + 'FC_ACC_MR_N',
               P + 'FC_A_LOAD', P + 'FC_BM13', P + 'FC_BM14', P + 'FC_BM17',
               P + 'FC_BM4', P + 'FC_BM6', P + 'FC_BM8', P + 'FC_B_LOAD',
               P + 'FC_MEM_STAT_BUSY', P + 'FC_MEM_STAT_NWE', P + 'FC_PSUM1',
               P + 'FC_PSUM12', P + 'FC_PSUM15']),
    # SHIFT_EN and DATA0 are inside each other's pocket walls
    dict(name='SE_D0',
         targets=[P + 'FC_SHIFT_EN', 'DATA0'],
         wall=[P + 'FC_PSUM0', P + 'FC_PSUM12', P + 'FC_PSUM13', P + 'FC_PSUM14',
               P + 'FC_PSUM2', P + 'FC_PSUM3', P + 'FC_PSUM_C3',
               P + 'FC_S12_16', P + 'FC_S34_16', P + 'FC_SUM10',
               P + 'FC_SUM11', '/B08_S17_FC1/FC_RQ_B23_0',
               '/B08_S17_FC1/FC_RQ_B23_3', 'DATA2', 'DATA3', 'DATA5',
               'DATA6', 'DATA7', 'FC1_REQ_QSTB']),
]

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]
ORDERMODE = os.environ.get('ORDERMODE', 'short')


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

    rebuild()
    print('start routed=%d  order=%s' % (routed_count(), ORDERMODE), flush=True)
    results = []
    for g in GROUPS:
        tg = [n for n in g['targets'] if n in state and not state[n]['segs']]
        if not tg:
            print('[%s] targets already routed' % g['name'], flush=True)
            continue
        wall = [n for n in g['wall']
                if n in state and state[n]['segs'] and n not in tg]
        members = tg + wall
        before = routed_count()
        snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                for x in members}
        for x in wall:
            state[x] = dict(segs=[], vias=[])
        rebuild()
        if ORDERMODE == 'target':
            order = tg + [x for x in sorted(wall, key=lambda y: R.net_span(mm.nets[y]))
                          if x not in tg]
        elif ORDERMODE == 'span_desc':
            order = sorted(members, key=lambda y: -R.net_span(mm.nets[y]))
        else:
            order = sorted(members, key=lambda y: R.net_span(mm.nets[y]))
        print('=== %s members=%d (targets %d, wall %d) before=%d'
              % (g['name'], len(members), len(tg), len(wall), before), flush=True)
        ok, bad = [], []
        for n in order:
            segs, vias = route_net(n)
            if segs is None:
                bad.append(n)
                print('  FAIL %-22s (%.0fs)' % (n.split('/')[-1], time.time() - t0),
                      flush=True)
            else:
                commit(n, segs, vias)
                ok.append(n)
        after = routed_count()
        tgt_ok = [n for n in tg if state[n]['segs']]
        print('  RESULT routed %d -> %d  targets_ok=%d/%d  failed_in_group=%s'
              % (before, after, len(tgt_ok), len(tg),
                 [x.split('/')[-1] for x in bad]), flush=True)
        results.append(dict(group=g['name'], members=len(members),
                            target_ok=len(tgt_ok), target_n=len(tg),
                            before=before, after=after,
                            failed=[x for x in bad],
                            secs=round(time.time() - t0, 1)))
        emit('C4_%s' % g['name'])
        if after <= before:
            print('  -> no net gain, rollback to %d' % before, flush=True)
            for x, s in snap.items():
                state[x] = s
            rebuild()
            print('  restored routed=%d' % routed_count(), flush=True)
        else:
            print('  -> ACCEPTED, routed=%d' % after, flush=True)

    emit('C4_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(results=results, elapsed=round(time.time() - t0, 1),
                   routed=routed_count(), failed=failed),
              open(os.path.join(OUTDIR, 'repair_v4_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d elapsed=%.0fs' % (routed_count(), len(failed),
                                                      time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
