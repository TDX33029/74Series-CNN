"""Measure the true routing ceiling for B09-3_FC2's 78 residual nets.

Approach: random restart hill-climbing over *route orders* with explicit
multi-blocker rip-up. A move rips up to K already-planned nets inside the
failing net's window, routes the failing net, and re-tries the ripped ones.
Score = number of nets in the accepted set. Only DRC-clean+connected nets count.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
T_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 1800.0
PASSES = int(sys.argv[2]) if len(sys.argv) > 2 else 40
OUT = 'scratch_b093_plan/plan_hill.json'

t0 = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
STEP = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
b = core.Board(dump, step=STEP)
idx = core.ExactIndex(b)
print('grid %dx%d init %.1fs' % (b.nx, b.ny, time.time() - t0), flush=True)

CACHE = {}


def span(net):
    ps = b.by_net[net]
    return (max(p.x for p in ps) - min(p.x for p in ps)) + \
           (max(p.y for p in ps) - min(p.y for p in ps))


def try_net(net, use_cache=False):
    if use_cache and net in CACHE:
        return CACHE[net]
    r = core.NetRouter(b, net, pad_margin=400.0)
    ok, res = r.route(max_states=1_500_000)
    got = None
    if ok:
        lines, vias = res['lines'], res['vias']
        if idx.connectivity(net, lines, vias) and not idx.check(net, lines, vias):
            got = (lines, vias)
    if use_cache:
        CACHE[net] = got
    return got


def rebuild(done):
    CACHE.clear()
    b.reset_occupancy()
    idx.reset_plan()
    for n, (lines, vias) in done.items():
        idx.add_plan(n, lines, vias)
        b.commit_plan(lines, vias)


def run_order(order):
    CACHE.clear()
    b.reset_occupancy()
    idx.reset_plan()
    done = {}
    for net in order:
        if time.time() - t0 > T_BUDGET:
            break
        got = try_net(net)
        if got is None:
            continue
        done[net] = got
        idx.add_plan(net, *got)
        b.commit_plan(*got)
    return done


def nbbox(net):
    ps = b.by_net[net]
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return min(xs) - 150, max(xs) + 150, min(ys) - 150, max(ys) + 150


def blockers_for(net, done, limit=14):
    x0, x1, y0, y1 = nbbox(net)
    res = []
    for n, (lines, vias) in done.items():
        if n == net:
            continue
        hit = False
        for (l, ax, ay, bx, by) in lines:
            if max(ax, bx) < x0 or min(ax, bx) > x1:
                continue
            if max(ay, by) < y0 or min(ay, by) > y1:
                continue
            hit = True
            break
        if hit:
            res.append(n)
    res.sort(key=lambda n: -span(n))
    return res[:limit]


orders = [('short', sorted(targets, key=lambda n: (len(b.by_net[n]), span(n)))),
          ('hard', sorted(targets, key=lambda n: (-len(b.by_net[n]), -span(n))))]
for k in range(PASSES):
    rnd = random.Random(70000 + k)
    keyed = [(rnd.random(), n) for n in targets]
    keyed.sort()
    orders.append(('rand%d' % k, [n for _, n in keyed]))

best_done, best_label = {}, 'none'
for label, order in orders:
    if time.time() - t0 > T_BUDGET * 0.55:
        break
    ts = time.time()
    done = run_order(order)
    print('  %-8s %2d  %.0fs' % (label, len(done), time.time() - ts), flush=True)
    if len(done) > len(best_done):
        best_done, best_label = done, label
        print('    *** best %d' % len(done), flush=True)

print('\n--- hill climb from %s (%d) ---' % (best_label, len(best_done)), flush=True)
rebuild(best_done)
current = dict(best_done)
best_snapshot = dict(current)
missing = [n for n in targets if n not in current]
rng = random.Random(1234)
K = 3
rounds = 0
while missing and time.time() - t0 < T_BUDGET:
    rounds += 1
    fnet = missing[0]
    cands = blockers_for(fnet, current, limit=16)
    if not cands:
        missing.pop(0)
        continue
    trial = min(K, len(cands))
    ripped = rng.sample(cands, trial)
    saved = {n: current[n] for n in ripped}
    for n in ripped:
        del current[n]
    rebuild(current)
    got = try_net(fnet)
    if got is None:
        current.update(saved)
        rebuild(current)
        # rotate order so we do not spin on this net forever
        missing.pop(0)
        missing.append(fnet)
        continue
    current[fnet] = got
    idx.add_plan(fnet, *got)
    b.commit_plan(*got)
    back_ok, back_bad = [], []
    for n in ripped:
        g2 = try_net(n)
        if g2 is None:
            back_bad.append(n)
        else:
            current[n] = g2
            idx.add_plan(n, *g2)
            b.commit_plan(*g2)
            back_ok.append(n)
    if len(current) > len(best_snapshot):
        best_snapshot = dict(current)
        print('    *** snapshot %d' % len(best_snapshot), flush=True)
    if rounds % 20 == 0:
        print('  round %d: +%s (%d, best %d)' % (
            rounds, fnet.split('/')[-1], len(current), len(best_snapshot)), flush=True)
    missing = [n for n in targets if n not in current]

print('\n=== FINAL %d / %d  (%.0fs)' % (len(current), len(targets), time.time() - t0), flush=True)
missing = [n for n in targets if n not in current]
print('MISSING(%d): %s' % (len(missing), ','.join(missing)), flush=True)

# independent verification on a clean index
idx.reset_plan()
okv = []
for n, (lines, vias) in current.items():
    idx.add_plan(n, lines, vias)
for n, (lines, vias) in current.items():
    if idx.connectivity(n, lines, vias) and not idx.check(n, lines, vias):
        okv.append(n)
    else:
        print('VERIFY FAIL', n, flush=True)
print('verified %d / %d' % (len(okv), len(current)), flush=True)

plan = []
for net in targets:
    if net not in okv:
        continue
    lines, vias = current[net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'routed': len(okv), 'targets': len(targets),
        'failed': [n for n in targets if n not in okv],
        'lines': sum(len(current[n][0]) for n in okv),
        'vias': sum(len(current[n][1]) for n in okv),
        'sec': round(time.time() - t0, 1)}
json.dump(meta, open(OUT.replace('.json', '_meta.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote %s (%d nets, %d lines, %d vias)' % (OUT, len(plan), meta['lines'], meta['vias']), flush=True)
