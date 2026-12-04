#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe: can a board's failed nets be routed at all on an EMPTY board?

If a net fails alone (nothing but pads), no amount of rip-up will help and the
cause is layout (pad sealed by neighbouring pads).  If it routes alone, the
failure is congestion and more search budget / a different order may fix it.

usage: probe_nets.py <dump> <plan> [--limit N]
"""
import json, os, sys, time
sys.path.insert(0, '.work_b04r_route_20261202/scripts')
import router_v18 as R


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    dump, plan = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 999
    R.ASTAR_W = 2.0
    R.ROUTE_LIMIT = 4000000
    R.PAD_INFLATE = float(os.environ.get('PAD', '10'))
    mm = R.Model(dump)
    pl = jl(plan)
    failed = [e['net'] for e in pl if e.get('failed') or not e.get('lines')][:limit]
    masks = R.build_masks(mm)          # pads only, no tracks
    ok = bad = 0
    for n in failed:
        pins = mm.nets[n]
        if len(pins) < 2:
            continue
        nid = mm.net_id[n]
        t0 = time.time()
        good = True
        for a, b, d in R.mst_edges(pins):
            res = R.route_edge(mm, masks, nid, pins[a], pins[b], lambda s: None)
            if res is None:
                good = False
                break
        if good:
            ok += 1
        else:
            bad += 1
        print(f'{"OK " if good else "NO "} {n} {time.time()-t0:.1f}s', flush=True)
    print(f'probe: routable-alone {ok}, impossible-alone {bad}')


if __name__ == '__main__':
    main()
