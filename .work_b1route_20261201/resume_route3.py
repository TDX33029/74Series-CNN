#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""续布：在既有计划基础上补失败网（router3 简单几何优先策略）。"""
import json, io, sys, math, time, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
import router3 as R3

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'


def load_into_grid(g, m, plan, skip_net=None):
    for e in plan:
        n = e['net']
        if e.get('failed') or n == skip_net or n not in m.nid:
            continue
        nid = m.nid[n]
        for l in e['lines']:
            li = R3.LIDX.get(l['Layer'])
            if li is None:
                continue
            g.stamp(nid, li, l['X1'], l['Y1'], l['X2'], l['Y2'])
        for v in e['vias']:
            g.stamp_via(nid, v[0], v[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--plan', default=A + r'\b1_plan_r3g.json')
    ap.add_argument('--out', default=A + r'\b1_plan_r3h.json')
    ap.add_argument('--nets', default='')
    ap.add_argument('--budget', type=float, default=240.0)
    a = ap.parse_args()

    m = R3.Model(a.model)
    g = R3.Grid(m)
    plan = json.load(io.open(a.plan, encoding='utf-8'))
    todo = [x.strip() for x in a.nets.split(',')] if a.nets else \
           [e['net'] for e in plan if e.get('failed')]
    print('[resume] %d nets: %s' % (len(todo), todo[:12]), flush=True)

    results = {e['net']: e for e in plan if not e.get('failed')}
    load_into_grid(g, m, plan)
    print('[resume] grid loaded', flush=True)

    still = {}
    for n in todo:
        t0 = time.time()
        nid = m.nid[n]
        pts = [(p['x'], p['y'], p) for p in m.nets[n]]
        seq = R3.nearest_order(pts) if n != '+VLED' else list(range(len(pts)))
        segs_all, vias_all = [], []
        fail = None
        for k in range(len(seq) - 1):
            if time.time() - t0 > a.budget:
                fail = 'budget %.0fs' % a.budget
                break
            pa, pb = pts[seq[k]], pts[seq[k + 1]]
            print('   edge %s.%s->%s.%s' % (pa[2]['des'], pa[2]['pad'],
                                            pb[2]['des'], pb[2]['pad']), flush=True)
            ok = g.ok_mask(nid)
            got = None
            common = [li for li in m.pad_layers(pa[2]) if li in m.pad_layers(pb[2])]
            for li in common:
                for _, _, cpts in R3.simple_paths((pa[0], pa[1]), (pb[0], pb[1])):
                    if all(g.seg_ok(ok, li, cpts[j][0], cpts[j][1],
                                    cpts[j + 1][0], cpts[j + 1][1])
                           for j in range(len(cpts) - 1)):
                        got = (li, cpts)
                        break
                if got:
                    break
            if got is None:
                got2 = R3.try_layer_hop(g, m, nid, pa, pb, ok)
                if got2 and got2[0] == 'HOP':
                    segs_all.extend(got2[1])
                    if got2[2] is not None:
                        vias_all.append([round(got2[2], 3), round(got2[3], 3)])
                    continue
            if got is None:
                path = R3.astar_fallback(g, m, nid, (pa[0], pa[1]), (pb[0], pb[1]),
                                         m.pad_layers(pa[2]), m.pad_layers(pb[2]),
                                         max_expand=3000000)
                if path is None:
                    fail = '%s.%s->%s.%s' % (pa[2]['des'], pa[2]['pad'],
                                             pb[2]['des'], pb[2]['pad'])
                    break
                segs, vias = R3.simplify_astar(path, g, nid)
                okall = all(g.seg_ok(g.ok_mask(nid), li2, x1, y1, x2, y2)
                            for (li2, x1, y1, x2, y2) in segs)
                if not okall:
                    fail = 'astar crosses obstacle: %s.%s->%s.%s' % (
                        pa[2]['des'], pa[2]['pad'], pb[2]['des'], pb[2]['pad'])
                    print('        ASTAR INVALID', flush=True)
                    break
                for (li2, x1, y1, x2, y2) in segs:
                    g.stamp(nid, li2, x1, y1, x2, y2)
                    segs_all.append(dict(Layer=R3.LAYERS[li2], X1=round(x1, 3),
                                         Y1=round(y1, 3), X2=round(x2, 3), Y2=round(y2, 3)))
                for (vx, vy) in vias:
                    g.stamp_via(nid, vx, vy)
                    vias_all.append([round(vx, 3), round(vy, 3)])
                continue
            li, cpts = got
            for j in range(len(cpts) - 1):
                g.stamp(nid, li, cpts[j][0], cpts[j][1], cpts[j + 1][0], cpts[j + 1][1])
                segs_all.append(dict(Layer=R3.LAYERS[li], X1=round(cpts[j][0], 3),
                                     Y1=round(cpts[j][1], 3), X2=round(cpts[j + 1][0], 3),
                                     Y2=round(cpts[j + 1][1], 3)))
        dt = time.time() - t0
        if fail:
            still[n] = fail
            print('  FAIL %-38s %s  %.1fs' % (n[:38], fail, dt), flush=True)
        else:
            results[n] = dict(net=n, width=R3.TRACK_W, lines=segs_all, vias=vias_all, failed=False)
            print('  OK   %-38s segs=%d vias=%d %.1fs' %
                  (n[:38], len(segs_all), len(vias_all), dt), flush=True)

    for n in still:
        results[n] = dict(net=n, width=R3.TRACK_W, lines=[], vias=[], failed=True)
    out = list(results.values())
    json.dump(out, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    tot_l = sum(len(x['lines']) for x in out)
    tot_v = sum(len(x['vias']) for x in out)
    print('[out] %s nets=%d lines=%d vias=%d failed=%d' %
          (a.out, len(out), tot_l, tot_v, len(still)))
    for n, why in still.items():
        print('  STILL FAILED:', n, '|', why)


if __name__ == '__main__':
    main()
