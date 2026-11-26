"""Final B09-3_FC2 residual router driver.

- Routes all 78 unplanned nets in a chosen order.
- Every net is checked by ExactIndex (DRC-exact distances, layer-aware) and by an
  electrical-connectivity union-find before being accepted.
- Failing / violating nets are dropped, then re-tried in later rounds.
- Applied copper of the 138 applied nets + all power copper is never modified.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT_PLAN = 'scratch_b093_plan/plan_round1.json'
MAX_STATES = 900_000
T_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 1800.0
ORDER = sys.argv[2] if len(sys.argv) > 2 else 'short'

t_all = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
b = core.Board(dump)
idx = core.ExactIndex(b)
print('grid %dx%d pads %d  init %.1fs' % (b.nx, b.ny, len(b.pads), time.time() - t_all), flush=True)
PRISTINE = {k: getattr(b, k).copy() for k in ('occT', 'occV')}


def reset():
    for k, v in PRISTINE.items():
        setattr(b, k, v.copy())


def span(net):
    ps = b.by_net[net]
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def make_order(kind):
    if kind == 'short':
        return sorted(targets, key=lambda n: (len(b.by_net[n]), span(n)))
    if kind == 'hard':
        return sorted(targets, key=lambda n: (-len(b.by_net[n]), -span(n)))
    if kind == 'span':
        return sorted(targets, key=lambda n: -span(n))
    if kind.startswith('rand'):
        rnd = random.Random(4242 + int(kind[4:]))
        k = [(rnd.random(), n) for n in targets]
        k.sort()
        return [n for _, n in k]
    return list(targets)


reset()
idx.reset_plan()
order = make_order(ORDER)
done, failed, violations = {}, [], {}
for i, net in enumerate(order):
    if time.time() - t_all > T_BUDGET:
        print('budget reached at %d/%d' % (i, len(order)), flush=True)
        break
    t0 = time.time()
    r = core.NetRouter(b, net)
    ok, res = r.route(max_states=MAX_STATES)
    dt = time.time() - t0
    if not ok:
        failed.append(net)
        print('[%2d] %-32s FAIL:%s %.1fs' % (i + 1, net, res.get('why'), dt), flush=True)
        continue
    lines, vias = res['lines'], res['vias']
    conn = idx.connectivity(net, lines, vias)
    bad = idx.check(net, lines, vias)
    if not conn or bad:
        violations[net] = {'conn': conn, 'viol': bad[:6], 'n': len(bad)}
        print('[%2d] %-32s REJECT conn=%s viol=%d %s %.1fs' % (
            i + 1, net, conn, len(bad), bad[:2], dt), flush=True)
        continue
    done[net] = (lines, vias)
    idx.add_plan(net, lines, vias)
    b.commit_plan(lines, vias)
    if dt > 2.0:
        print('[%2d] %-32s OK lines=%d vias=%d %.1fs' % (i + 1, net, len(lines), len(vias), dt), flush=True)

print('\n=== %s: routed %d / %d  (%.0fs)' % (ORDER, len(done), len(order), time.time() - t_all), flush=True)
print('FAILED(%d): %s' % (len(failed), ','.join(failed)), flush=True)
print('REJECTED(%d): %s' % (len(violations), ','.join(violations)), flush=True)

plan = []
for net in order:
    if net not in done:
        continue
    lines, vias = done[net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
json.dump(plan, open(OUT_PLAN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'order': ORDER, 'routed': len(done), 'targets': len(targets),
        'failed': failed, 'rejected': {k: {'conn': v['conn'], 'n': v['n']} for k, v in violations.items()},
        'vias': sum(len(v[1]) for v in done.values()),
        'lines': sum(len(v[0]) for v in done.values()),
        'sec': round(time.time() - t_all, 1)}
json.dump(meta, open(OUT_PLAN.replace('.json', '_meta.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote %s (%d nets) %s' % (OUT_PLAN, len(plan), json.dumps(meta)[:400]), flush=True)
