#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local rip-up & reroute on top of the accepted v7 plan.

For each net still missing from the plan:
  1. try to route it on the existing copper
  2. if no path, tear up the N nets whose tracks overlap its corridor most
  3. reroute victims first (shortest first), then the target
  4. widen N up to 3 attempts
"""
import json, math, sys, time, os
from collections import defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from b1_ml_route import (Router, LAYERS, LIDX, LNAME, NL, NX, NY, STEP, TRACK_INFLATE,
                         raster_line, mst_edges, mst_edges_idx, TRACK_W, POWER)

A = '.work/auth'
DUMP = os.path.join(A, 'b1_dump_20261201.json')
SEED = os.path.join(A, 'b1_grid_plan_v7.json')
OUT = os.path.join(A, 'b1_ripup_plan.json')
REP = os.path.join(A, 'b1_ripup_report.json')
HW = 1.2
LIMIT = 1500000

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', default=SEED)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--rep', default=REP)
    ap.add_argument('--margin', default='')
    _a = ap.parse_args()
    SEED, OUT, REP = _a.seed, _a.out, _a.rep


def load_board():
    d = json.load(open(DUMP, encoding='utf-8'))
    pads = []
    nets = defaultdict(list)
    for c in d['components']:
        for p in c['pads']:
            p = dict(p); p['ref'] = c['designator']; p['pad'] = p.get('padNumber') or p.get('pad')
            pads.append(p)
            if p.get('net'):
                nets[p['net']].append(p)
    return pads, nets


def short(n):
    return n.split('/')[-1]


def make_netobj(net, pins):
    ls = set(p.get('layer') for p in pins)
    kind = 'smd_only' if ls == {2} else ('th_only' if ls == {12} else 'mixed')
    return {'net': net, 'short': short(net), 'pins': pins, 'kind': kind,
            'led': any(str(p['ref']).upper().startswith('LED') for p in pins),
            'mst': mst_edges(pins), 'mst_idx': mst_edges_idx(pins)}


def build_router(pads, nets, plan_entries):
    r = Router(pads, nets)
    r.hw = HW
    r.limit = LIMIT
    for e in plan_entries:
        for s in e.get('lines') or []:
            raster_line(r.tracks, s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2'], TRACK_INFLATE)
        for v in e.get('vias') or []:
            for li in range(NL):
                raster_line(r.tracks, li, v[0], v[1], v[0], v[1], 20.0)
    return r


def route_net(r, n):
    pins = n['pins']
    allow_th, allow_smd = r.allow_sets(pins)
    r.begin_net(allow_th, allow_smd)
    segs, err = [], None
    connected = set()
    for (i, j, _d) in n['mst_idx']:
        if not connected:
            dst = j
        elif i in connected and j not in connected:
            dst = j
        elif j in connected and i not in connected:
            dst = i
        else:
            dst = j
        if connected:
            starts = []
            for k in sorted(connected):
                starts += r.pin_states(pins[k], allow_th, allow_smd)
        else:
            starts = r.pin_states(pins[i], allow_th, allow_smd)
        goals = r.pin_states(pins[dst], allow_th, allow_smd)
        path = r.astar(starts, goals, allow_th, allow_smd, goal_xy=(pins[dst]['x'], pins[dst]['y']))
        if not path:
            err = f'{pins[i]["ref"]}.{pins[i]["pad"]}->{pins[j]["ref"]}.{pins[j]["pad"]}'
            break
        runs = []
        cur_li = path[0][2]; cur = [(path[0][0], path[0][1])]
        for (ix, iy, li) in path[1:]:
            if li == cur_li:
                cur.append((ix, iy))
            else:
                runs.append((cur_li, cur)); cur_li = li; cur = [(ix, iy)]
        runs.append((cur_li, cur))
        from b1_ml_route import simplify_run
        for (li, run) in runs:
            bf = lambda x, y, li=li: r.blocked_at(li, x, y, allow_th, allow_smd)
            reduced = simplify_run(run, bf)
            pts = [(ix * STEP, iy * STEP) for ix, iy in reduced]
            for m in range(len(pts) - 1):
                x1, y1 = pts[m]; x2, y2 = pts[m + 1]
                if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                    continue
                segs.append({'Layer': li, 'X1': round(x1, 3), 'Y1': round(y1, 3),
                             'X2': round(x2, 3), 'Y2': round(y2, 3)})
                r.commit_seg(li, x1, y1, x2, y2)
        connected.add(i); connected.add(j)
    if err or not segs:
        return None, err
    return {'net': n['net'], 'width': TRACK_W, 'lines': segs, 'vias': [], 'failed': False}, None


def corridor_victims(plan_entries, target, margin, topn):
    """nets whose tracks come closest to the target's MST corridor"""
    boxes = []
    for A_, B_ in target['mst']:
        boxes.append((min(A_['x'], B_['x']) - margin, min(A_['y'], B_['y']) - margin,
                      max(A_['x'], B_['x']) + margin, max(A_['y'], B_['y']) + margin))
    score = defaultdict(float)
    for e in plan_entries:
        if not e.get('lines'):
            continue
        for s in e['lines']:
            sx0, sx1 = min(s['X1'], s['X2']), max(s['X1'], s['X2'])
            sy0, sy1 = min(s['Y1'], s['Y2']), max(s['Y1'], s['Y2'])
            L = math.hypot(s['X2'] - s['X1'], s['Y2'] - s['Y1'])
            for (bx0, by0, bx1, by1) in boxes:
                ox = min(sx1, bx1) - max(sx0, bx0)
                oy = min(sy1, by1) - max(sy0, by0)
                if ox >= 0 and oy >= 0:
                    score[e['net']] += L
                    break
    return [k for k, _ in sorted(score.items(), key=lambda kv: -kv[1])[:topn]]


def main():
    t0 = time.time()
    pads, nets = load_board()
    plan = json.load(open(SEED, encoding='utf-8'))
    plan = [e for e in plan if e.get('lines')]
    covered = {e['net'] for e in plan}
    missing = []
    for net, pins in nets.items():
        if not net or short(net) in POWER or net.startswith('UNCONNECTED') or len(pins) < 2:
            continue
        if net not in covered:
            missing.append(make_netobj(net, pins))
    missing.sort(key=lambda n: sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in n['mst']))
    print(f'plan nets {len(plan)}, missing {len(missing)}: {[n["short"] for n in missing]}')

    log = {'ripped': [], 'still_missing': [], 'rounds': []}
    for tgt in missing:
        done = False
        for attempt, (margin, topn) in enumerate([(150, 6), (250, 10), (350, 16)]):
            # 1) try as-is
            r = build_router(pads, nets, plan)
            entry, err = route_net(r, tgt)
            if entry:
                plan.append(entry)
                covered.add(tgt['net'])
                print(f'OK   {tgt["short"]} on existing copper ({len(entry["lines"])} segs)')
                log['rounds'].append({'net': tgt['short'], 'attempt': 0, 'result': 'ok-direct'})
                done = True
                break
            # 2) rip up and reroute
            victims = corridor_victims(plan, tgt, margin, topn)
            victim_objs = []
            keep = []
            for e in plan:
                if e['net'] in victims:
                    pins = nets.get(e['net']) or []
                    if len(pins) >= 2:
                        victim_objs.append(make_netobj(e['net'], pins))
                else:
                    keep.append(e)
            victim_objs.sort(key=lambda n: sum(math.hypot(a['x'] - b['x'], a['y'] - b['y']) for a, b in n['mst']))
            r = build_router(pads, nets, keep)
            new_entries = []
            lost = []
            for v in victim_objs:
                ve, _e = route_net(r, v)
                if ve:
                    new_entries.append(ve)
                else:
                    lost.append(v['short'])
            te, terr = route_net(r, tgt)
            if te:
                plan = keep + new_entries + [te]
                covered = {e['net'] for e in plan}
                print(f'OK   {tgt["short"]} after rip-up {len(victim_objs)} nets '
                      f'(margin={margin}, lost_victims={len(lost)}) segs={len(te["lines"])}')
                log['ripped'].append({'net': tgt['short'], 'victims': [v['short'] for v in victim_objs],
                                      'lost_victims': lost, 'attempt': attempt + 1})
                log['rounds'].append({'net': tgt['short'], 'attempt': attempt + 1, 'result': 'ok-ripup'})
                done = True
                break
            print(f'     {tgt["short"]} attempt{attempt+1}: still no path after ripping {len(victim_objs)}')
            log['rounds'].append({'net': tgt['short'], 'attempt': attempt + 1, 'result': 'fail', 'err': terr})
        if not done:
            log['still_missing'].append(tgt['short'])
            print(f'GIVE UP {tgt["short"]}')

    # final sweep: any net in plan that failed to reroute should be reported
    final_missing = []
    for net, pins in nets.items():
        if not net or short(net) in POWER or net.startswith('UNCONNECTED') or len(pins) < 2:
            continue
        if net not in {e['net'] for e in plan}:
            final_missing.append(short(net))

    json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log.update({'plan_nets': len(plan), 'final_missing': final_missing,
                'segs': sum(len(e['lines']) for e in plan), 'elapsed': round(time.time() - t0, 1)})
    json.dump(log, open(REP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'DONE plan={len(plan)} segs={log["segs"]} final_missing={final_missing} elapsed={log["elapsed"]}s')


if __name__ == '__main__':
    main()
