#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Negotiated-congestion router: v17 ordering + rip-up / reroute of blockers.

Greedy routing seals DIP pad escapes on dense boards.  Every failed net here is
provably routable on an empty board, so after the first pass we repeatedly:
  1) rebuild the copper masks from the committed state,
  2) retry every pending edge,
  3) for still-failing nets, rip up the nets whose traces seal the failed pad,
     route the failed net first, then reroute the ripped nets,
  4) keep going while something changes.
"""
import sys, os, json, math, time, argparse
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router_v18 as R


def blockers_near(m, model, pad, radius, exclude, limit=6):
    ix0 = int((pad['x'] - radius) // R.STEP)
    ix1 = int((pad['x'] + radius) // R.STEP)
    iy0 = int((pad['y'] - radius) // R.STEP)
    iy1 = int((pad['y'] + radius) // R.STEP)
    cand = {}
    for iy in range(max(0, iy0), min(R.NY, iy1 + 1)):
        for ix in range(max(0, ix0), min(R.NX, ix1 + 1)):
            d = math.hypot(ix * R.STEP - pad['x'], iy * R.STEP - pad['y'])
            for li in range(R.NL):
                k = m['trk_net'][li][iy, ix]
                if k != -99 and k != exclude:
                    nm = model.net_names[k]
                    if nm:
                        cand[nm] = min(cand.get(nm, 1e9), d)
            k = m['via_net'][iy, ix]
            if k != -99 and k != exclude and k is not None:
                nm = model.net_names[int(k)]
                if nm:
                    cand[nm] = min(cand.get(nm, 1e9), d)
    out = [n for n, _ in sorted(cand.items(), key=lambda t: t[1])][:limit]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--report', required=True)
    ap.add_argument('--w', type=float, default=0.0)
    ap.add_argument('--iters', type=int, default=8)
    ap.add_argument('--rip-radius', type=float, default=55.0)
    ap.add_argument('--time', type=float, default=3600.0)
    ap.add_argument('--seed', default='', help='existing plan to start from (skip initial pass)')
    ap.add_argument('--first', default='', help='JSON list of nets to route before everything else')
    ap.add_argument('--only', default='', help='JSON list: with --seed, only these nets are re-routed')
    ap.add_argument('--rip-any', action='store_true',
                    help='with --only: allow ripping blocker nets outside the target set')
    ap.add_argument('--no-rip', action='store_true', help='never rip blockers; leave failures pending')
    ap.add_argument('--rip-max', type=int, default=6, help='max blocker nets to rip per failure')
    args = ap.parse_args()
    if args.w:
        R.ASTAR_W = args.w
    elif os.environ.get('ROUTE_W'):
        # weighted A*: 1.35 is near-optimal but explores ~7x more nodes than
        # W=2.0 for the long connector edges, and never finds a shorter path
        # that the negotiation phase could not have used.
        R.ASTAR_W = float(os.environ['ROUTE_W'])
    print(f'[w] ASTAR_W={R.ASTAR_W}', flush=True)

    t0 = time.time()
    log = lambda s: print(s, flush=True)
    model = R.Model(args.model)
    POWER = {'GND', '+5V', '+VLED'}
    routable = []
    skipped = {}
    for n, pins in model.nets.items():
        if n in POWER:
            skipped[n] = 'power-pour'
            continue
        if n == '' or n.startswith('UNCONNECTED-'):
            skipped[n] = 'no-net'
            continue
        if len(pins) < 2:
            skipped[n] = 'single-pad'
            continue
        routable.append(n)

    tasks = []
    for n in routable:
        pins = model.nets[n]
        for idx, (a, b, d) in enumerate(R.mst_edges(pins)):
            pa, pb = pins[a], pins[b]
            smd = pa['layer'] in (1, 2) or pb['layer'] in (1, 2)
            if not smd:
                prio, key = 2, -d
            elif model.cls(n) == 'LED':
                prio, key = 1, d
            elif os.environ.get('ROUTE_ORDER') == 'short':
                # pad-escape nets are tiny and have almost no freedom; routing
                # them after the long trunks seals them.  Shortest first.
                prio, key = 0, d
            else:
                prio, key = 0, -d
            tasks.append(dict(prio=prio, key=key, net=n, idx=idx, pa=pa, pb=pb, d=d,
                              done=False, tries=0))
    if args.first:
        first = set(json.load(open(args.first, encoding='utf-8')))
        for t in tasks:
            if t['net'] in first:
                t['prio'] = -1
                t['key'] = t['d']
        log(f'[first] {len(first)} nets get top priority')
    tasks.sort(key=lambda t: (t['prio'], t['key'], t['net'], t['idx']))
    log(f'[order] nets={len(routable)} edges={len(tasks)}')

    state = {n: dict(segs=[], vias=[]) for n in routable}

    def replay(m, net):
        nid = model.net_id[net]
        e = state[net]
        for (li, x1, y1, x2, y2) in e['segs']:
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2, R.TRACK_INFLATE, nid)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, nid)
        for (vx, vy) in e['vias']:
            R.mark_via(m, vx, vy, nid)

    def rebuild():
        m = R.build_masks(model)
        for n in routable:
            if state[n]['segs'] or state[n]['vias']:
                replay(m, n)
        # 电源网种子铜(GND/+5V/+VLED缝合线/孔)同样入模作障碍(不可撕):
        # 旧实现 state 只含可布网, 电源铜被完全忽略 -> 信号线压电源孔。
        for e in power_geo:
            nid = model.net_id.get(e['net'])
            if nid is None:
                continue
            for s in e.get('lines') or []:
                li = s['Layer']
                R.raster_seg(m['trk'][li], m['trk_net'][li], s['X1'], s['Y1'], s['X2'], s['Y2'],
                             R.TRACK_INFLATE, nid)
                R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], s['X1'], s['Y1'], s['X2'], s['Y2'],
                             R.VIA_TRK_INFLATE, nid)
            for v in e.get('vias') or []:
                R.mark_via(m, float(v[0]), float(v[1]), nid)
        return m

    def commit(n, res):
        segs, vias, _ = res
        state[n]['segs'].extend(segs)
        for v in vias:
            if v not in state[n]['vias']:
                state[n]['vias'].append(v)

    onlyset = None
    seed_geo = {}           # net -> (lines, vias) as they were on the board
    if args.only:
        onlyset = set(json.load(open(args.only, encoding='utf-8')))
    power_geo = []
    if args.seed:
        seed = json.load(open(args.seed, encoding='utf-8'))
        failed_nets = set()
        for e in seed:
            n = e['net']
            if n not in state:
                if n in POWER and (e.get('lines') or e.get('vias')):
                    power_geo.append(e)
                continue
            if e.get('lines'):
                # A net that already had copper must never come out of this
                # run with less copper: if a rip-any pass cannot re-route it,
                # the emitter falls back to this geometry (K-new).
                seed_geo[n] = (e['lines'], e.get('vias') or [])
            state[n]['segs'] = [(s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2'])
                                for s in e['lines']]
            state[n]['vias'] = [(float(x), float(y)) for x, y in e.get('vias') or []]
            if e.get('failed') or not e['lines']:
                failed_nets.add(n)
        if onlyset is not None:
            for t in tasks:
                t['done'] = t['net'] not in onlyset
            log(f'[only] {len(onlyset)} nets restricted')
        else:
            for t in tasks:
                t['done'] = t['net'] not in failed_nets
        log(f'[seed] failed nets={len(failed_nets)} pending edges='
            f'{sum(1 for t in tasks if not t["done"])}')
        log(f'[power-obs] replayed power seed nets={len(power_geo)} '
            f'segs={sum(len(e.get("lines") or []) for e in power_geo)} '
            f'vias={sum(len(e.get("vias") or []) for e in power_geo)}')
        m = rebuild()
    else:
        m = R.build_masks(model)
        # A failing long edge at the full 8M expansion budget costs 1-2 minutes,
        # so the first pass caps the search: a cheap miss here is retried in the
        # iteration phase, where only the pending nets pay the full price.
        p0cap = int(os.environ.get('ROUTE_PASS0_EXPAND', '250000'))
        # The expansion a successful search needs grows with the edge length, so
        # a blanket low cap forces every long connector edge to be re-searched
        # 3-4 times.  Give long edges the full budget on their first attempt and
        # keep the cheap cap for the short pad-escape edges.
        mid = int(os.environ.get('ROUTE_PASS0_MID', '1000000'))
        full = int(os.environ.get('ROUTE_PASS0_FULL', str(R.MAX_EXPAND)))
        log(f'  pass0 expand cap {p0cap} (mid {mid} >600mil, full {full} >1800mil)')
        for ti, t in enumerate(tasks):
            d = t['d']
            R.ROUTE_LIMIT = p0cap if d < 600 else (mid if d < 1800 else full)
            res = R.route_edge(model, m, model.net_id[t['net']], t['pa'], t['pb'],
                               lambda s: None)
            if res is None:
                t['tries'] += 1
            else:
                commit(t['net'], res)
                t['done'] = True
            if (ti + 1) % 20 == 0:
                log(f'  pass0 {ti+1}/{len(tasks)} pending={sum(1 for x in tasks if not x["done"])} '
                    f'{time.time()-t0:.0f}s')
            if (ti + 1) % 10 == 0 and time.time() - t0 > args.time:
                log(f'  pass0 time budget hit at {ti+1}/{len(tasks)}')
                break
        R.ROUTE_LIMIT = None

    stuck = set()
    # Escalate the search budget instead of paying 8M expansions on every
    # still-failing edge in the first retry.
    caps = [int(x) for x in os.environ.get('ROUTE_ITER_EXPAND',
                                           '1000000,3000000,8000000').split(',')]
    for it in range(args.iters):
        # "stuck" only means "no blocker to rip at this budget"; the next
        # iteration pays a bigger expansion cap and may well find a path, so
        # the marker must not survive into it (B10A-2 ARGMAX_BUSY_N was declared
        # unroutable at 1M/3M although 3M alone proves it routable).
        stuck = set()
        pend = [t for t in tasks if not t['done']]
        if not pend:
            break
        if time.time() - t0 > args.time:
            log('  time budget hit')
            break
        R.ROUTE_LIMIT = caps[min(it, len(caps) - 1)]
        log(f'  [iter {it}] cap {R.ROUTE_LIMIT} pending {len(pend)}')
        m = rebuild()
        fixed = 0
        for t in pend:
            if t['done']:
                continue
            res = R.route_edge(model, m, model.net_id[t['net']], t['pa'], t['pb'],
                               lambda s: None)
            if res is not None:
                commit(t['net'], res)
                t['done'] = True
                fixed += 1
            else:
                t['tries'] += 1
        pend = [t for t in tasks if not t['done']]
        log(f'[iter {it}] pending={len(pend)} retried_fixed={fixed} {time.time()-t0:.0f}s')
        if not pend:
            break
        # choose the net with the most failed edges that is not stuck
        bynet = defaultdict(list)
        for t in pend:
            bynet[t['net']].append(t)
        cands = [(len(v), n) for n, v in bynet.items() if n not in stuck]
        if not cands:
            break
        cands.sort(reverse=True)
        _, target = cands[0]
        bl = set()
        for t in bynet[target]:
            bl |= set(blockers_near(m, model, t['pa'], args.rip_radius,
                                    model.net_id[target]))
            bl |= set(blockers_near(m, model, t['pb'], args.rip_radius,
                                    model.net_id[target]))
        bl = {b for b in bl if b in state and (state[b]['segs'] or state[b]['vias'])}
        if onlyset is not None and not args.rip_any:
            # In delta mode the board keeps every non-target net's copper; the
            # router may only free space by ripping nets it is allowed to write.
            # With --rip-any the connector is allowed to free real space by
            # ripping any neighbour; those nets are re-routed right below and
            # the emitter restores their seed geometry if they still fail.
            bl &= onlyset
        if args.rip_max and len(bl) > args.rip_max:
            keep = list(bl)[:args.rip_max]
            bl = set(keep)
            log(f'  [rip-max] limited to {len(bl)}: {sorted(bl)}')
        if args.no_rip:
            log(f'  [{target}] no-rip mode -> stuck')
            stuck.add(target)
            continue
        if not bl:
            log(f'  [{target}] no rip-able blockers -> stuck')
            stuck.add(target)
            continue
        log(f'  [{target}] ripping {sorted(bl)}')
        for b in bl:
            state[b] = dict(segs=[], vias=[])
            for t in tasks:
                if t['net'] == b:
                    t['done'] = False
        m = rebuild()
        # target first
        for t in bynet[target]:
            res = R.route_edge(model, m, model.net_id[target], t['pa'], t['pb'],
                               lambda s: None)
            if res is not None:
                commit(target, res)
                t['done'] = True
        # then the ripped nets, in original order
        for t in tasks:
            if t['done'] or t['net'] not in bl:
                continue
            res = R.route_edge(model, m, model.net_id[t['net']], t['pa'], t['pb'],
                               lambda s: None)
            if res is not None:
                commit(t['net'], res)
                t['done'] = True

    R.ROUTE_LIMIT = None
    # emit
    plan = []
    report = {'nets': {}, 'failed': {}, 'skipped': skipped}
    for n in routable:
        e = state[n]
        bad = [t for t in tasks if t['net'] == n and not t['done']]
        if (bad or not e['segs']) and n in seed_geo:
            # rip-any rips neighbours to make room; if one of them could not be
            # re-routed, keep exactly the copper it already had on the board
            # instead of emitting it as failed (that would delete a good net).
            gl, gv = seed_geo[n]
            plan.append(dict(net=n, width=R.TRACK_W, lines=gl,
                             vias=[[round(x, 3), round(y, 3)] for x, y in gv],
                             failed=False, restored_from_seed=True))
            report['nets'][n] = dict(cls=model.cls(n), pins=len(model.nets[n]),
                                     segs=len(gl), vias=len(gv), restored=True)
            continue
        if bad or not e['segs']:
            report['failed'][n] = 'no path'
            plan.append(dict(net=n, width=R.TRACK_W, lines=[], vias=[], failed=True))
        else:
            lines = [dict(Layer=li, X1=round(x1, 3), Y1=round(y1, 3),
                          X2=round(x2, 3), Y2=round(y2, 3))
                     for (li, x1, y1, x2, y2) in e['segs']]
            plan.append(dict(net=n, width=R.TRACK_W, lines=lines,
                             vias=[[round(x, 3), round(y, 3)] for x, y in e['vias']],
                             failed=False))
            report['nets'][n] = dict(cls=model.cls(n), pins=len(model.nets[n]),
                                     segs=len(lines), vias=len(e['vias']),
                                     length=sum(math.hypot(s['X2'] - s['X1'], s['Y2'] - s['Y1'])
                                                for s in lines),
                                     layers=sorted({s['Layer'] for s in lines}))
    report['summary'] = dict(routed=len(report['nets']), failed=len(report['failed']),
                             lines=sum(len(p['lines']) for p in plan),
                             vias=sum(len(p['vias']) for p in plan),
                             elapsed=round(time.time() - t0, 1))
    json.dump(plan, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(report, open(args.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log(json.dumps(report['summary']))
    log('failed: ' + str(list(report['failed'])))


if __name__ == '__main__':
    main()
