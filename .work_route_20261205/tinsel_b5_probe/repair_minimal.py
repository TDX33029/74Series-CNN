# -*- coding: utf-8 -*-
"""v3: minimal rip sets for the five remaining connector-escape nets.

Pocket decomposition (scipy label on the router masks, run_C/plan_best_C1.json)
showed that each failing pad sits in a small pocket whose wall is mostly
*connector pads of other nets* (physical, unroutable-around) plus a handful of
tracks / vias of 2-6 nets.  Ripping the whole wall (16 nets) loses nets; ripping
only the few nets that contribute TRACK or VIA cells to the wall is the minimal
move that can open the pocket.

For each candidate rip set we route the target, then every ripped net, and keep
the result only when nothing is lost (monotone).
"""
import json, os, sys, time, itertools
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R
import numpy as np
from scipy import ndimage

BOARD = 'B08A_FC1_b5'
ROOT = '.work_route_20261205/out_v_tinsel/%s' % BOARD
DUMP = '.work_route_20261205/dumps/%s.json' % BOARD
OUTDIR = os.path.join(ROOT, 'run_C')
IN_PLAN = os.path.join(OUTDIR, 'plan_best_C1.json')

# pocket-wall nets that contribute tracks/vias (PAD-only walls excluded: they are
# the neighbouring connector pads and can never be ripped)
POCKET = {
    '/B08_S09_FC1/FC_BM9': {
        0: ['/B08_S09_FC1/FC_ACCSUM_C5', '/B08_S09_FC1/FC_PSUM12',
            '/B08_S09_FC1/FC_BM4', '/B08_S09_FC1/FC_BM8'],
        1: ['/B08_S09_FC1/FC_BM17', '/B08_S09_FC1/FC_PSUM15',
            '/B08_S09_FC1/FC_PSUM1', '/B08_S09_FC1/FC_MEM_STAT_NWE',
            '/B08_S09_FC1/FC_B_LOAD', '/B08_S09_FC1/FC_BM14'],
    },
    '/B08_S09_FC1/FC_BM7': {
        0: ['/B08_S09_FC1/FC_ACCSUM_C5', '/B08_S09_FC1/FC_PSUM12',
            '/B08_S09_FC1/FC_BM4', '/B08_S09_FC1/FC_BM8'],
        1: ['/B08_S09_FC1/FC_BM17', '/B08_S09_FC1/FC_PSUM15',
            '/B08_S09_FC1/FC_PSUM1', '/B08_S09_FC1/FC_MEM_STAT_NWE',
            '/B08_S09_FC1/FC_B_LOAD', '/B08_S09_FC1/FC_BM14'],
    },
    '/B08_S09_FC1/FC_BM5': {
        0: ['/B08_S09_FC1/FC_ACCSUM_C5', '/B08_S09_FC1/FC_PSUM12',
            '/B08_S09_FC1/FC_BM4', '/B08_S09_FC1/FC_BM8'],
        1: ['/B08_S09_FC1/FC_BM17', '/B08_S09_FC1/FC_PSUM15',
            '/B08_S09_FC1/FC_PSUM1', '/B08_S09_FC1/FC_MEM_STAT_NWE',
            '/B08_S09_FC1/FC_B_LOAD', '/B08_S09_FC1/FC_BM14'],
    },
    '/B08_S09_FC1/FC_SHIFT_EN': {
        0: ['/B08_S09_FC1/FC_S12_16', '/B08_S09_FC1/FC_PSUM14',
            '/B08_S09_FC1/FC_S34_16', '/B08_S09_FC1/FC_PSUM13',
            '/B08_S09_FC1/FC_PSUM12', '/B08_S09_FC1/FC_PSUM0',
            '/B08_S09_FC1/FC_PSUM_C3'],
        1: ['/B08_S09_FC1/FC_PSUM2', '/B08_S09_FC1/FC_PSUM3',
            '/B08_S09_FC1/FC_SUM10', '/B08_S09_FC1/FC_SUM11',
            '/B08_S17_FC1/FC_RQ_B23_0', '/B08_S17_FC1/FC_RQ_B23_3',
            'DATA2', 'DATA3', 'DATA5', 'DATA6', 'FC1_REQ_QSTB'],
    },
    'DATA0': {
        0: ['/B08_S09_FC1/FC_ACCSUM_C2', '/B08_S09_FC1/FC_ACCSUM_C3',
            '/B08_S09_FC1/FC_ACC_LD', '/B08_S09_FC1/FC_ACC_MR_N',
            '/B08_S09_FC1/FC_A_LOAD', '/B08_S09_FC1/FC_BM10',
            '/B08_S09_FC1/FC_BM11', '/B08_S09_FC1/FC_BM13',
            '/B08_S09_FC1/FC_BM15', '/B08_S09_FC1/FC_BM17',
            '/B08_S09_FC1/FC_BM4', '/B08_S09_FC1/FC_BM6',
            '/B08_S09_FC1/FC_BM8', '/B08_S09_FC1/FC_B_LOAD',
            '/B08_S09_FC1/FC_MEM_STAT_NWE', '/B08_S09_FC1/FC_PSUM0',
            '/B08_S09_FC1/FC_PSUM1', '/B08_S09_FC1/FC_PSUM12',
            '/B08_S09_FC1/FC_PSUM13', '/B08_S09_FC1/FC_PSUM14',
            '/B08_S09_FC1/FC_PSUM15', '/B08_S09_FC1/FC_PSUM2',
            '/B08_S09_FC1/FC_PSUM_C3', '/B08_S09_FC1/FC_S12_16',
            '/B08_S09_FC1/FC_S34_16', '/B08_S09_FC1/FC_SUM10',
            '/B08_S09_FC1/FC_SUM11', '/B08_S09_FC1/FC_SUM12',
            '/B08_S09_FC1/FC_SUM13', '/B08_S09_FC1/FC_SUM14',
            '/B08_S09_FC1/FC_SUM15', '/B08_S09_FC1/FC_SUM24',
            '/B08_S09_FC1/FC_SUM27', '/B08_S09_FC1/FC_SUM30',
            '/B08_S09_FC1/FC_SUM8', '/B08_S09_FC1/FC_SUM9',
            '/B08_S17_FC1/FC_RQ_B23_0', '/B08_S17_FC1/FC_RQ_B23_3',
            '/B08_S17_FC1/FC_RQ_HIGH_L0_0', '/B08_S17_FC1/FC_RQ_HIGH_L0_2',
            '/B08_S17_FC1/FC_RQ_HIGH_L0_4', '/B08_S17_FC1/FC_RQ_HIGH_L1_2',
            '/B08_S17_FC1/FC_RQ_HIGH_L1_3', '/B08_S17_FC1/FC_RQ_HIGH_L2_0',
            '/B08_S17_FC1/FC_RQ_NEG_N', '/B08_S17_FC1/FC_RQ_QVAL4',
            '/B08_S17_FC1/FC_RQ_QVAL5', '/B08_S17_FC1/FC_RQ_QVAL6',
            '/B08_S17_FC1/FC_RQ_QVAL7', '/B08_S17_FC1/FC_RQ_SAT0',
            '/B08_S17_FC1/FC_RQ_SAT1', '/B08_S17_FC1/FC_RQ_SAT2',
            '/B08_S17_FC1/FC_RQ_SAT3', '/B08_S17_FC1/FC_RQ_SAT4',
            '/B08_S17_FC1/FC_RQ_SAT6', '/B08_S17_FC1/FC_RQ_SAT_ANY',
            'CLK', 'DATA1', 'DATA2', 'DATA3', 'DATA4', 'DATA5', 'DATA6',
            'DATA7', 'FC1_ACC11', 'FC1_ACC12', 'FC1_ACC13', 'FC1_ACC14',
            'FC1_ACC15', 'FC1_ACC16', 'FC1_ACC17', 'FC1_ACC18', 'FC1_ACC19',
            'FC1_ACC20', 'FC1_ACC21', 'FC1_ACC24', 'FC1_ACC25', 'FC1_ACC26',
            'FC1_ACC27', 'FC1_ACC29', 'FC1_ACC31', 'FC1_ACC9'],
        1: ['/B08_S09_FC1/FC_PSUM13', '/B08_S09_FC1/FC_S12_16',
            '/B08_S09_FC1/FC_PSUM12', '/B08_S09_FC1/FC_PSUM14',
            '/B08_S09_FC1/FC_S34_16', '/B08_S09_FC1/FC_PSUM0',
            '/B08_S09_FC1/FC_PSUM13', '/B08_S09_FC1/FC_PSUM_C3'],
    },
}
# keep DATA0's per-pad wall small: only the pads the net actually owns
DATA0_KEEP = 8

R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
CAPS = [int(x) for x in os.environ.get('CAPS', '8000000').split(',')]
ORDER = os.environ.get('ORDER', 'BM9,BM7,BM5,SHIFT_EN,DATA0').split(',')


def short(n):
    return n.split('/')[-1]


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
    print('start routed=%d' % routed_count(), flush=True)
    results = []
    for tag in ORDER:
        # resolve target
        cand = [n for n in plan_order if short(n) == tag]
        if not cand:
            continue
        n = cand[0]
        if state[n]['segs']:
            print('[%s] already routed' % tag, flush=True)
            continue
        hints = POCKET.get(n, {})
        # de-duplicate, keep only nets that currently have copper
        seen, rip_all = set(), []
        for k in hints:
            for x in hints[k]:
                if x in state and x != n and x not in seen and state[x]['segs']:
                    seen.add(x)
                    rip_all.append(x)
        if n == 'DATA0':
            # 85 candidates -> only try the smallest useful subsets
            sets = [rip_all[:6], rip_all[:4], rip_all[:2]]
        else:
            sets = [rip_all,
                    rip_all[:2], rip_all[1:3], rip_all[:1],
                    rip_all[2:4], rip_all[1:2], rip_all[3:5]]
        print('=== %s  candidates=%d' % (tag, len(rip_all)), flush=True)
        best_local = None
        for rip in sets:
            rip = [x for x in rip if state[x]['segs']]
            if not rip:
                continue
            snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                    for x in [n] + rip}
            before = routed_count()
            for x in rip:
                state[x] = dict(segs=[], vias=[])
            rebuild()
            nt = time.time()
            segs, vias = route_net(n)
            if segs is None:
                for x, s in snap.items():
                    state[x] = s
                rebuild()
                print('  rip%s -> target still sealed (%.0fs)'
                      % ([short(x) for x in rip], time.time() - nt), flush=True)
                continue
            commit(n, segs, vias)
            lost = []
            for x in sorted(rip, key=lambda y: R.net_span(mm.nets[y])):
                s2, v2 = route_net(x)
                if s2 is None:
                    lost.append(x)
                else:
                    commit(x, s2, v2)
            after = routed_count()
            print('  rip%s -> loss=%d routed %d->%d (%.0fs)'
                  % ([short(x) for x in rip], len(lost), before, after,
                     time.time() - nt), flush=True)
            if not lost:
                results.append(dict(net=n, ripped=rip, ok=True, before=before,
                                    after=after, secs=round(time.time() - t0, 1)))
                best_local = 'done'
                emit('C3_%s' % tag)
                break
            for x, s in snap.items():
                state[x] = s
            rebuild()
        if best_local is None:
            results.append(dict(net=n, ok=False))
            print('[%s] no monotone rip set found' % tag, flush=True)

    emit('C3_final')
    failed = [n for n in plan_order if not state[n]['segs']]
    json.dump(dict(results=results, elapsed=round(time.time() - t0, 1),
                   routed=routed_count(), failed=failed),
              open(os.path.join(OUTDIR, 'repair_v3_log.json'), 'w', encoding='utf-8'),
              indent=1)
    print('DONE routed=%d failed=%d elapsed=%.0fs' % (routed_count(), len(failed),
                                                      time.time() - t0), flush=True)
    print('still failing:', failed, flush=True)


if __name__ == '__main__':
    main()
