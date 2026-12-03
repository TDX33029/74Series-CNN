#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Route a handful of stubborn nets one at a time against an existing plan.

usage: repair_serial.py <model> <plan_in> <plan_out> <targets.json> [--via-inflate N]
                       [--pad-inflate N] [--limit N]

Each target net is tried on its own: the plan's copper (minus that net) is the
obstacle set.  Nets are ordered by their shortest edge, because a short escape
that is sealed today may open once a neighbour has found its via.
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R


def main():
    mp, pin, pout, tp = sys.argv[1:5]
    def opt(name, default):
        return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    via_inflate = opt('--via-inflate', 30.0)
    track_inflate = opt('--track-inflate', 10.5)
    via_trk_inflate = opt('--via-trk-inflate', 10.5)
    pad_inflate = opt('--pad-inflate', 10.0)
    limit = int(opt('--limit', 8000000))
    R.PAD_INFLATE = pad_inflate
    R.VIA_PAD_INFLATE = via_inflate
    R.TRACK_INFLATE = track_inflate
    R.VIA_TRK_INFLATE = via_trk_inflate
    R.ASTAR_W = 2.0
    R.ROUTE_LIMIT = limit

    mm = R.Model(mp)
    plan = json.load(open(pin, encoding='utf-8'))
    pmap = {e['net']: e for e in plan if e.get('lines')}
    targets = [n for n in json.load(open(tp, encoding='utf-8')) if n in mm.net_id]
    print(f'plan nets {len(pmap)}  targets {len(targets)}  '
          f'via_inflate {via_inflate} pad_inflate {pad_inflate}', flush=True)

    def build(exclude):
        masks = R.build_masks(mm)
        for n, e in pmap.items():
            if n == exclude:
                continue
            k = mm.net_id[n]
            for s in e['lines']:
                R.raster_seg(masks['trk'][s['Layer']], masks['trk_net'][s['Layer']],
                             s['X1'], s['Y1'], s['X2'], s['Y2'], R.TRACK_INFLATE, k)
                R.raster_seg(masks['via_trk'][s['Layer']], masks['via_trk_net'][s['Layer']],
                             s['X1'], s['Y1'], s['X2'], s['Y2'], R.VIA_TRK_INFLATE, k)
            for v in (e.get('vias') or []):
                R.mark_via(masks, v[0], v[1], k)
        return masks

    def edges_of(n):
        pins = mm.nets[n]
        return [(pins[a], pins[b], d) for a, b, d in R.mst_edges(pins)]

    todo = []
    for n in targets:
        if n in pmap:
            continue
        es = edges_of(n)
        todo.append((min(e[2] for e in es), n))
    todo.sort()
    print('to do:', [(round(d), n) for d, n in todo], flush=True)

    for dmin, n in todo:
        nid = mm.net_id[n]
        masks = build(n)
        segs, vias, ok = [], [], True
        t0 = time.time()
        for pa, pb, d in edges_of(n):
            res = R.route_edge(mm, masks, nid, pa, pb, lambda s: None)
            if res is None:
                ok = False
                break
            segs.extend(res[0])
            vias.extend(res[1])
        if not ok:
            print(f'  {n}: FAIL {time.time()-t0:.0f}s')
            continue
        lines = [{'Layer': li, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2}
                 for (li, x1, y1, x2, y2) in segs]
        pmap[n] = {'net': n, 'width': 10, 'lines': lines, 'vias': vias, 'failed': False}
        print(f'  {n}: OK {len(lines)} lines {len(vias)} vias {time.time()-t0:.0f}s',
              flush=True)
        json.dump(list(pmap.values()), open(pout, 'w', encoding='utf-8'),
                  ensure_ascii=False)

    missing = [n for _, n in todo if n not in pmap]
    json.dump(list(pmap.values()), open(pout, 'w', encoding='utf-8'), ensure_ascii=False)
    print('still failing:', missing, flush=True)
    return 0 if not missing else 2


if __name__ == '__main__':
    sys.exit(main())
