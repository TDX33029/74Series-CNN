"""Pass-based router with per-net progress and multiple orderings.

Usage: python -I driver.py <time_budget_sec> <max_passes> [order...]

Each pass rebuilds target-net copper from the pristine board (applied copper
always immutable). Best pass by (failures, vias, length) is written out.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT = 'scratch_b093_plan/best_plan.json'
MX = 900_000

T_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 3600
MAXP = int(sys.argv[2]) if len(sys.argv) > 2 else 6
ORDERS = sys.argv[3].split(',') if len(sys.argv) > 3 else ['short', 'hard', 'rand0', 'rand1', 'rand2', 'rand3']

t_start = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
base = ds_router.Board(dump, step=5.0)
print('grid %dx%d pads %d  init %.1fs' % (base.nx, base.ny, len(base.pads), time.time() - t_start), flush=True)
PRISTINE = {k: getattr(base, k).copy() for k in ('padT', 'padV', 'occT', 'occV')}
for k, v in PRISTINE.items():
    setattr(base, k, v.copy())


def reset():
    for k, v in PRISTINE.items():
        setattr(base, k, v.copy())


def span(net):
    ps = base.by_net[net]
    if len(ps) < 2:
        return 0
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def order_of(kind):
    if kind == 'short':
        return sorted(targets, key=lambda n: (len(base.by_net[n]), span(n)))
    if kind == 'hard':
        return sorted(targets, key=lambda n: (-len(base.by_net[n]), -span(n)))
    if kind == 'span':
        return sorted(targets, key=lambda n: -span(n))
    if kind.startswith('rand'):
        rnd = random.Random(2000 + int(kind[4:]))
        k = [(rnd.random(), n) for n in targets]
        k.sort()
        return [n for _, n in k]
    return list(targets)


def commit(lines, vias):
    for (l, x1, y1, x2, y2) in lines:
        base.stamp(base.occT[l], x1, y1, x2, y2, ds_router.TRK_M)
        base.stamp(base.occV[l], x1, y1, x2, y2, ds_router.VIA_M)
    for (x, y) in vias:
        rr = int(math.ceil((ds_router.VIA_VIA_M + 3) / base.step))
        ix, iy = base.snap(x, y)
        ix0, ix1 = max(0, ix - rr), min(base.nx - 1, ix + rr)
        iy0, iy1 = max(0, iy - rr), min(base.ny - 1, iy + rr)
        xs = base.xmin + np.arange(ix0, ix1 + 1) * base.step
        ys = base.ymin + np.arange(iy0, iy1 + 1) * base.step
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        for l in range(ds_router.NL):
            base.occT[l, iy0:iy1 + 1, ix0:ix1 + 1][D < ds_router.VIA_M] = 1
            base.occV[l, iy0:iy1 + 1, ix0:ix1 + 1][D < ds_router.VIA_VIA_M] = 1


def run_pass(kind):
    reset()
    order = order_of(kind)
    done, failed = {}, []
    t0 = time.time()
    for i, net in enumerate(order):
        t1 = time.time()
        r = ds_router.NetRouter(base, net)
        ok, res = r.route(max_states=MX)
        dt = time.time() - t1
        if ok:
            done[net] = (res['lines'], res['vias'])
            commit(res['lines'], res['vias'])
        else:
            failed.append(net)
        if dt > 3 or not ok or (i + 1) % 20 == 0:
            print('  [%2d/%d] %-32s %s %.1fs  ok=%d fail=%d' % (
                i + 1, len(order), net, 'OK' if ok else 'FAIL:' + str(res.get('why')),
                dt, len(done), len(failed)), flush=True)
    nl = sum(len(v[0]) for v in done.values())
    nv = sum(len(v[1]) for v in done.values())
    ln = sum(math.hypot(x2 - x1, y2 - y1) for v in done.values() for (_, x1, y1, x2, y2) in v[0])
    print('PASS %-8s ok=%2d fail=%2d lines=%4d vias=%3d len=%.0f  %.0fs' % (
        kind, len(done), len(failed), nl, nv, ln, time.time() - t0), flush=True)
    if failed:
        print('   FAILED:', ','.join(failed), flush=True)
    return {'kind': kind, 'done': done, 'failed': failed,
            'lines': nl, 'vias': nv, 'length': ln, 'sec': round(time.time() - t0, 1)}


best = None
res_all = []
for kind in ORDERS[:MAXP]:
    if time.time() - t_start > T_BUDGET and best is not None:
        print('budget hit, stopping', flush=True)
        break
    res = run_pass(kind)
    res_all.append({k: res[k] for k in ('kind', 'lines', 'vias', 'length', 'sec', 'failed')})
    score = (len(res['failed']), res['vias'], res['length'])
    if best is None or score < best[0]:
        best = (score, res)
        print('  *** new best: %d failures, %d vias' % (len(res['failed']), res['vias']), flush=True)

score, res = best
plan = []
for net in targets:
    if net in res['done']:
        lines, vias = res['done'][net]
        plan.append({'net': net, 'width': 10.0,
                     'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                                'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                     'vias': [[float(x), float(y)] for (x, y) in vias],
                     'failed': False})
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'best': res['kind'], 'routed': len(res['done']), 'failed': res['failed'],
        'lines': res['lines'], 'vias': res['vias'], 'length': res['length'],
        'passes': res_all, 'total_sec': round(time.time() - t_start, 1)}
json.dump(meta, open('scratch_b093_plan/best_meta.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('\nBEST=%s routed=%d failed=%d -> %s' % (res['kind'], len(res['done']), len(res['failed']), OUT), flush=True)
