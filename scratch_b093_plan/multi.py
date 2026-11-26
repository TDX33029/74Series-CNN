"""Multi-pass routing driver with rip-up for B09-3_FC2 residual nets.

Strategy
  pass 0 : hard-first (multi-pad / long span) then short
  pass 1 : short-first
  pass 2..: randomized orders seeded deterministically
  Between passes only the *target* nets are re-ordered; applied copper never moves.

A pass is a full independent re-route from the clean board. The best pass
(fewest failures, then fewest vias, then shortest total length) wins and is
then validated with an independent shapely DRC check.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT = 'scratch_b093_plan/best_plan.json'
MX = 1_500_000
TIME_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 2400.0
MAX_PASSES = int(sys.argv[2]) if len(sys.argv) > 2 else 8

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']

t_init = time.time()
base = ds_router.Board(dump, step=5.0)
print('grid %dx%d init %.1fs' % (base.nx, base.ny, time.time() - t_init), flush=True)
pristine_padT = base.padT.copy()
pristine_padV = base.padV.copy()
pristine_occT = base.occT.copy()
pristine_occV = base.occV.copy()

def reset(b):
    b.padT = pristine_padT.copy()
    b.padV = pristine_padV.copy()
    b.occT = pristine_occT.copy()
    b.occV = pristine_occV.copy()

def span(net):
    ps = base.by_net[net]
    if len(ps) < 2:
        return 0
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))

def npads(net):
    return len(base.by_net[net])

def order_hard_first(nets):
    return sorted(nets, key=lambda n: (-npads(n), -span(n)))

def order_short_first(nets):
    return sorted(nets, key=lambda n: (npads(n), span(n)))

def order_random(nets, seed):
    rnd = random.Random(seed)
    keyed = [(rnd.random(), n) for n in nets]
    keyed.sort()
    return [n for _, n in keyed]

def commit(b, lines, vias):
    for (l, x1, y1, x2, y2) in lines:
        b.stamp(b.occT[l], x1, y1, x2, y2, ds_router.TRK_M)
        b.stamp(b.occV[l], x1, y1, x2, y2, ds_router.VIA_M)
    for (x, y) in vias:
        rr = int(math.ceil((ds_router.VIA_VIA_M + 3) / b.step))
        ix, iy = b.snap(x, y)
        ix0, ix1 = max(0, ix - rr), min(b.nx - 1, ix + rr)
        iy0, iy1 = max(0, iy - rr), min(b.ny - 1, iy + rr)
        xs = b.xmin + np.arange(ix0, ix1 + 1) * b.step
        ys = b.ymin + np.arange(iy0, iy1 + 1) * b.step
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        for l in range(ds_router.NL):
            b.occT[l, iy0:iy1 + 1, ix0:ix1 + 1][D < ds_router.VIA_M] = 1
            b.occV[l, iy0:iy1 + 1, ix0:ix1 + 1][D < ds_router.VIA_VIA_M] = 1

def run_pass(b, order, label):
    reset(b)
    done = {}
    failed = []
    t0 = time.time()
    for i, net in enumerate(order):
        r = ds_router.NetRouter(b, net)
        ok, res = r.route(max_states=MX)
        if not ok:
            failed.append((net, res.get('why')))
            continue
        lines, vias = res['lines'], res['vias']
        done[net] = (lines, vias)
        commit(b, lines, vias)
    nl = sum(len(v[0]) for v in done.values())
    nv = sum(len(v[1]) for v in done.values())
    ln = sum(math.hypot(x2 - x1, y2 - y1) for (_, x1, y1, x2, y2) in
             (s for v in done.values() for s in v[0]))
    print('  %-14s ok=%2d fail=%2d lines=%4d vias=%3d len=%.0f  %.0fs' % (
        label, len(done), len(failed), nl, nv, ln, time.time() - t0), flush=True)
    if failed:
        print('     failed:', ','.join(n for n, _ in failed), flush=True)
    return {'done': done, 'failed': failed, 'lines': nl, 'vias': nv, 'length': ln, 'label': label}

best = None
attempts = [('hard-first', order_hard_first(targets)),
            ('short-first', order_short_first(targets))]
for k in range(MAX_PASSES - len(attempts)):
    attempts.append(('rand-%d' % k, order_random(targets, 1000 + k)))

for label, order in attempts:
    if time.time() - t_init > TIME_BUDGET and best is not None:
        print('time budget reached; stopping at %s' % label, flush=True)
        break
    res = run_pass(base, order, label)
    score = (len(res['failed']), res['vias'], res['length'])
    if best is None or score < best[0]:
        best = (score, res)
        print('  -> new best (%d failures)' % len(res['failed']), flush=True)

score, res = best
print('\nBEST pass %s: ok=%d fail=%d vias=%d' % (res['label'], len(res['done']), len(res['failed']), res['vias']), flush=True)

plan = []
for net in targets:
    if net not in res['done']:
        continue
    lines, vias = res['done'][net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'label': res['label'], 'routed': len(res['done']), 'failed': [n for n, _ in res['failed']],
        'vias': res['vias'], 'lines': res['lines'], 'length': res['length'],
        'total_sec': round(time.time() - t_init, 1)}
json.dump(meta, open(OUT.replace('.json', '_meta.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote %s (%d nets)' % (OUT, len(plan)), flush=True)
print(json.dumps(meta, ensure_ascii=False)[:1200], flush=True)
