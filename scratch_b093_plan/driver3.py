"""B09-3_FC2 final driver: multi-round with rip-up.

Each round: build a fresh board (applied copper only), re-route the remaining
nets in a new order, and keep whatever passes exact DRC + connectivity.
Between rounds, only *planned* copper is discarded; applied copper never moves.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT = 'scratch_b093_plan/plan_multi.json'
MAX_STATES = 900_000
T_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 2400.0

t0 = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
TARGETSET = set(targets)

b = core.Board(dump)
idx = core.ExactIndex(b)
print('grid %dx%d pads %d init %.1fs' % (b.nx, b.ny, len(b.pads), time.time() - t0), flush=True)


def span(net):
    ps = b.by_net[net]
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def orders():
    yield 'short', sorted(targets, key=lambda n: (len(b.by_net[n]), span(n)))
    yield 'hard', sorted(targets, key=lambda n: (-len(b.by_net[n]), -span(n)))
    yield 'span-desc', sorted(targets, key=lambda n: -span(n))
    for k in range(8):
        rnd = random.Random(9000 + k)
        keyed = [(rnd.random(), n) for n in targets]
        keyed.sort()
        yield 'rand%d' % k, [n for _, n in keyed]


def route_order(order, seed_done=None):
    """Fresh board; optionally pre-place already-good nets, then route the rest."""
    b.reset_occupancy()
    idx.reset_plan()
    done = {}
    if seed_done:
        for net, (lines, vias) in seed_done.items():
            done[net] = (lines, vias)
            idx.add_plan(net, lines, vias)
            b.commit_plan(lines, vias)
    failed = []
    for net in order:
        if net in done:
            continue
        if time.time() - t0 > T_BUDGET:
            failed.append(net)
            continue
        r = core.NetRouter(b, net)
        ok, res = r.route(max_states=MAX_STATES)
        if not ok:
            failed.append(net)
            continue
        lines, vias = res['lines'], res['vias']
        if not idx.connectivity(net, lines, vias):
            failed.append(net)
            continue
        bad = idx.check(net, lines, vias)
        if bad:
            failed.append(net)
            continue
        done[net] = (lines, vias)
        idx.add_plan(net, lines, vias)
        b.commit_plan(lines, vias)
    return done, failed


best_done, best_failed = {}, list(targets)
best_label = 'none'
rounds_log = []
# round 1: all orders, keep best
for label, order in orders():
    if time.time() - t0 > T_BUDGET:
        break
    rs = time.time()
    done, failed = route_order(order)
    rounds_log.append({'round': 'fresh-' + label, 'routed': len(done), 'failed': len(failed)})
    print('  fresh %-10s routed=%2d failed=%2d  %.0fs' % (label, len(done), len(failed), time.time() - rs), flush=True)
    if len(done) > len(best_done):
        best_done, best_failed, best_label = done, failed, 'fresh-' + label
        print('    *** best so far: %d' % len(done), flush=True)

# round 2..N: keep best copper, retry the failures in several orders
for k in range(6):
    if not best_failed or time.time() - t0 > T_BUDGET:
        break
    rnd = random.Random(555 + k)
    keyed = [(rnd.random(), n) for n in best_failed]
    keyed.sort()
    order = [n for _, n in keyed]
    rs = time.time()
    done, failed = route_order(order, seed_done=best_done)
    rounds_log.append({'round': 'ripup%d' % k, 'routed': len(done), 'failed': len(failed)})
    print('  ripup%d (retry %d)  routed=%2d failed=%2d  %.0fs' % (
        k, len(order), len(done), len(failed), time.time() - rs), flush=True)
    if len(done) > len(best_done):
        best_done, best_failed = done, failed
        best_label = 'ripup%d' % k
        print('    *** best so far: %d' % len(done), flush=True)

print('\n=== BEST %s: routed %d / %d  (%.0fs)' % (best_label, len(best_done), len(targets), time.time() - t0), flush=True)
print('STILL FAILED(%d): %s' % (len(best_failed), ','.join(best_failed)), flush=True)

plan = []
for net in targets:
    if net not in best_done:
        continue
    lines, vias = best_done[net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'best': best_label, 'routed': len(best_done), 'targets': len(targets),
        'failed': best_failed, 'rounds': rounds_log,
        'lines': sum(len(v[0]) for v in best_done.values()),
        'vias': sum(len(v[1]) for v in best_done.values()),
        'sec': round(time.time() - t0, 1)}
json.dump(meta, open(OUT.replace('.json', '_meta.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote %s (%d nets)' % (OUT, len(plan)), flush=True)
