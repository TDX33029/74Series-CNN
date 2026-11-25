#!/usr/bin/env python3
"""B04-2_CONV1 targeted router driver with the REAL board outline.

Differences vs tools/routing_batch/route_targeted.py:
  * the dump's AABB outline (minX=-5, maxX=3942.0079, minY=-3233.3465, maxY=5)
    is replaced by the TRUE board-edge rectangle read from `pcb export-dsn`
    (x 0..3937.01, y -3228.35..0), inset by a configurable margin (default 30 mil)
    so no track/via can land within the DRC copper-to-edge rule (11.8 mil).
  * stage 2 support: existing copper already on the board is injected into the
    snapshot so it becomes a protected obstacle. Every later stage therefore
    respects the copper produced by earlier stages, which keeps the UNION of all
    stages self-consistent (the merged-plan bug of two independent passes).
  * signal nets are taken from the live DRC / pad list, not from a stale index.

No editor access. No EasyEDA autorouter.

Usage:
  # stage A: all signal nets, from an unrouted board
  python -I route_b042.py --board dump.json --out plan_A.json \
      --nets auto --order hard [--inset 30] [--max-states 1500000]

  # stage B: only the nets that stage A failed, with plan_A pre-seeded
  python -I route_b042.py --board dump.json --out plan_B.json \
      --nets from-file failed_A.json --seed plan_A.json --order failures
"""
import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', '..', '..', '..', 'B06_batch', 'route_b062'))
import manual_router2 as m  # noqa: E402

REAL_RECT = (0.0, 3937.01, -3228.35, 0.0)   # x0, x1, y0, y1 from export-dsn centreline

POWER = {'GND', '+5V', '+VLED', 'VLED'}


def patch_outline(dump, inset):
    x0, x1, y0, y1 = REAL_RECT
    dump = json.loads(json.dumps(dump))          # deep copy
    dump['outline'] = dict(dump.get('outline') or {})
    dump['outline']['bbox'] = {'minX': x0 + inset, 'maxX': x1 - inset,
                               'minY': y0 + inset, 'maxY': y1 - inset}
    dump['outline']['source'] = 'real-rect-inset-%g' % inset
    return dump


def inject_copper(dump, plan_entries):
    """Append plan copper to the snapshot's copper lists so build_seed sees it."""
    copper = dump.setdefault('copper', {})
    lines = copper.setdefault('lines', [])
    vias = copper.setdefault('vias', [])
    LAYER_IDS = [1, 2, 15, 16, 17, 18]
    n_l = n_v = 0
    for e in plan_entries:
        net = e['net']
        for l in e.get('lines', []):
            lines.append({'net': net, 'layer': LAYER_IDS[int(l['Layer'])],
                          'startX': l['X1'], 'startY': l['Y1'],
                          'endX': l['X2'], 'endY': l['Y2']})
            n_l += 1
        for v in e.get('vias', []):
            vias.append({'net': net, 'x': v[0], 'y': v[1]})
            n_v += 1
    return n_l, n_v


def signal_nets(dump):
    """All nets that have >=2 pads and are not power nets."""
    cnt = {}
    for c in dump['components']:
        for p in c['pads']:
            n = (p.get('net') or '').strip()
            if n:
                cnt[n] = cnt.get(n, 0) + 1
    return [n for n, k in cnt.items() if k >= 2 and n not in POWER]


def spans(dump):
    sp = {}
    for c in dump['components']:
        for p in c['pads']:
            n = (p.get('net') or '').strip()
            if not n:
                continue
            r = sp.setdefault(n, [p['x'], p['x'], p['y'], p['y'], 0])
            r[0] = min(r[0], p['x'])
            r[1] = max(r[1], p['x'])
            r[2] = min(r[2], p['y'])
            r[3] = max(r[3], p['y'])
            r[4] += 1
    return sp


def order_nets(nets, sp, mode):
    if mode == 'hard':
        # widest multi-pin nets first: they need the most room
        return sorted(nets, key=lambda n: (-sp.get(n, [0, 0, 0, 0, 0])[4],
                                           -(sp.get(n, [0, 0, 0, 0, 0])[1] - sp.get(n, [0, 0, 0, 0, 0])[0]),
                                           n))
    if mode == 'short':
        # short/local nets first so they get their direct channels
        return sorted(nets, key=lambda n: (sp.get(n, [0, 0, 0, 0])[1] - sp.get(n, [0, 0, 0, 0])[0]
                                           + sp.get(n, [0, 0, 0, 0])[3] - sp.get(n, [0, 0, 0, 0])[2],
                                           n))
    if mode == 'failures':
        return list(dict.fromkeys(nets))
    return sorted(nets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--nets', default='auto', help="'auto' or a JSON file of net names")
    ap.add_argument('--order', default='hard', choices=['hard', 'short', 'failures', 'plain'])
    ap.add_argument('--seed', default='', help='plan JSON to inject as pre-existing copper')
    ap.add_argument('--inset', type=float, default=30.0)
    ap.add_argument('--max-states', type=int, default=1500000)
    ap.add_argument('--rounds', type=int, default=0)
    ap.add_argument('--rip-k', type=int, default=4)
    ap.add_argument('--failed-out', default='')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    raw = json.load(open(args.board, encoding='utf-8'))
    dump = patch_outline(raw, args.inset)

    seed_plan = []
    if args.seed:
        seed_plan = json.load(open(args.seed, encoding='utf-8'))
        nl, nv = inject_copper(dump, seed_plan)
        print('injected seed copper: %d lines, %d vias' % (nl, nv), flush=True)

    if args.nets == 'auto':
        targets = signal_nets(raw)
    else:
        targets = [n for n in json.load(open(args.nets, encoding='utf-8')) if n]

    pad_nets = {p.get('net') for c in raw['components'] for p in (c.get('pads') or [])}
    targets = [n for n in dict.fromkeys(targets) if n in pad_nets and n not in POWER]
    sp = spans(raw)
    targets = order_nets(targets, sp, args.order)
    print('targets %d, order=%s, inset=%g mil, max-states=%d'
          % (len(targets), args.order, args.inset, args.max_states), flush=True)

    r = m.Router(dump)
    print('grid %dx%d x %d layers; bbox x %.1f..%.1f y %.1f..%.1f'
          % (r.nx, r.ny, r.NL, r.xmin, r.xmax, r.ymin, r.ymax), flush=True)

    # protect existing copper nets (stage B): everything with copper already
    existing = set()
    for ln in (dump.get('copper') or {}).get('lines') or []:
        n = (ln.get('net') or '').strip()
        if n:
            existing.add(n)
    nseed = r.seed_plan([e for e in seed_plan if e.get('net') in r.net_val])
    print('seeded %d protected copper objects over %d nets'
          % (nseed, len(r.protected)), flush=True)

    failed = []
    t0 = time.time()
    for i, net in enumerate(targets):
        ts = time.time()
        ok, why = r.route_net(net, max_states=args.max_states)
        if not ok:
            failed.append((net, why))
        if args.verbose or (i + 1) % 10 == 0 or not ok:
            print('[%d/%d] %s %s tracks=%d vias=%d fail=%d %.1fs'
                  % (i + 1, len(targets), net.split('/')[-1],
                     'OK' if ok else 'FAIL:' + why,
                     r.stats['tracks'], r.stats['vias'], len(failed),
                     time.time() - ts), flush=True)
    print('pass done %.1fs routed=%d failed=%d'
          % (time.time() - t0, len(targets) - len(failed), len(failed)), flush=True)

    for rnd in range(1, args.rounds + 1):
        if not failed:
            break
        print('-- rip-up round %d (%d failed)' % (rnd, len(failed)), flush=True)
        requeue, still = [], []
        for net, _ in failed:
            pads = r.nets.get(net, [])
            if not pads:
                still.append((net, 'no-pads'))
                continue
            x0 = min(p.x for p in pads) - 110
            x1 = max(p.x for p in pads) + 110
            y0 = min(p.y for p in pads) - 110
            y1 = max(p.y for p in pads) + 110
            ix0 = max(0, int((x0 - r.xmin) // m.STEP))
            ix1 = min(r.nx - 1, int((x1 - r.xmin) // m.STEP))
            iy0 = max(0, int((y0 - r.ymin) // m.STEP))
            iy1 = min(r.ny - 1, int((y1 - r.ymin) // m.STEP))
            cnt = {}
            for l in range(r.NL):
                arr = r.occ_track[l]
                for yy in range(iy0, iy1 + 1):
                    base = yy * r.nx
                    for xx in range(ix0, ix1 + 1):
                        v = int(arr[base + xx])
                        if v:
                            cnt[v] = cnt.get(v, 0) + 1
            order = sorted(cnt.items(), key=lambda kv: -kv[1])
            ripped = []
            for val, _c in order[:args.rip_k]:
                name = None
                for nn, vv in r.net_val.items():
                    if vv == val:
                        name = nn
                        break
                if name and name in r.plan and name not in r.protected:
                    r.remove_net(name)
                    ripped.append(name)
            ok, why = r.route_net(net, max_states=args.max_states)
            if ok:
                requeue.extend(ripped)
            else:
                still.append((net, why))
                requeue.extend(ripped)
        for net in dict.fromkeys(requeue):
            if net in r.plan:
                continue
            ok, why = r.route_net(net, max_states=args.max_states)
            if not ok:
                still.append((net, why))
        failed = list(dict.fromkeys(still))
        print('round %d plan=%d failed=%d' % (rnd, len(r.plan), len(failed)), flush=True)

    n = r.dump_plan(args.out)
    print('plan nets %d -> %s' % (n, args.out), flush=True)
    print('FAILED %d: %s' % (len(failed),
                             ','.join(n for n, _ in failed)[:2000]), flush=True)
    if args.failed_out:
        json.dump([{'net': n, 'why': w} for n, w in failed],
                  open(args.failed_out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
