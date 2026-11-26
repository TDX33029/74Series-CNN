"""B09-3_FC2 final driver v2: fresh multi-order passes + targeted rip-up.

For each still-failing net F:
  * find already-planned nets whose copper bbox intersects F's routing window
  * try ripping each such net P (one at a time), re-route F, then re-route P
  * keep the swap only if both end up DRC-clean and connected
Applied copper (138 nets + power) is never touched.
"""
import json, sys, time, math, random
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT = 'scratch_b093_plan/plan_final.json'
MAX_STATES = 900_000
T_BUDGET = float(sys.argv[1]) if len(sys.argv) > 1 else 2400.0

t0 = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
b = core.Board(dump)
idx = core.ExactIndex(b)
print('grid %dx%d init %.1fs' % (b.nx, b.ny, time.time() - t0), flush=True)


def span(net):
    ps = b.by_net[net]
    return (max(p.x for p in ps) - min(p.x for p in ps)) + \
           (max(p.y for p in ps) - min(p.y for p in ps))


def try_net(net):
    r = core.NetRouter(b, net)
    ok, res = r.route(max_states=MAX_STATES)
    if not ok:
        return None, res.get('why')
    lines, vias = res['lines'], res['vias']
    if not idx.connectivity(net, lines, vias):
        return None, 'conn'
    if idx.check(net, lines, vias):
        return None, 'clearance'
    return (lines, vias), 'ok'


def build(order):
    b.reset_occupancy()
    idx.reset_plan()
    done, failed = {}, []
    for net in order:
        if time.time() - t0 > T_BUDGET:
            failed.append(net)
            continue
        got, why = try_net(net)
        if got is None:
            failed.append(net)
            continue
        done[net] = got
        idx.add_plan(net, *got)
        b.commit_plan(*got)
    return done, failed


def rebuild(done):
    """Recreate board + exact index from a dict of accepted nets."""
    b.reset_occupancy()
    idx.reset_plan()
    for net, (lines, vias) in done.items():
        idx.add_plan(net, lines, vias)
        b.commit_plan(lines, vias)


def net_bbox(net):
    ps = b.by_net[net]
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return min(xs) - 160, max(xs) + 160, min(ys) - 160, max(ys) + 160


def blockers(fail_net, done):
    fx0, fx1, fy0, fy1 = net_bbox(fail_net)
    out = []
    for net, (lines, vias) in done.items():
        hit = False
        for (l, x1, y1, x2, y2) in lines:
            if max(x1, x2) < fx0 or min(x1, x2) > fx1:
                continue
            if max(y1, y2) < fy0 or min(y1, y2) > fy1:
                continue
            hit = True
            break
        if not hit:
            for (vx, vy) in vias:
                if fx0 <= vx <= fx1 and fy0 <= vy <= fy1:
                    hit = True
                    break
        if hit:
            out.append(net)
    out.sort(key=lambda n: -span(n))
    return out


orders = []
orders.append(('short', sorted(targets, key=lambda n: (len(b.by_net[n]), span(n)))))
orders.append(('hard', sorted(targets, key=lambda n: (-len(b.by_net[n]), -span(n)))))
for k in range(6):
    rnd = random.Random(31000 + k)
    keyed = [(rnd.random(), n) for n in targets]
    keyed.sort()
    orders.append(('rand%d' % k, [n for _, n in keyed]))

best = ({}, list(targets), 'none')
for label, order in orders:
    if time.time() - t0 > T_BUDGET * 0.45:
        break
    ts = time.time()
    done, failed = build(order)
    print('  pass %-8s routed=%2d failed=%2d %.0fs' % (label, len(done), len(failed), time.time() - ts), flush=True)
    if len(done) > len(best[0]):
        best = (done, failed, label)
        print('    *** best %d' % len(done), flush=True)

done, failed, label = best
print('\n--- rip-up phase from %s (%d routed, %d failed) ---' % (label, len(done), len(failed)), flush=True)

# best-of-first pass copper is authoritative from here on
rebuild(done)
improved = True
it = 0
while improved and time.time() - t0 < T_BUDGET:
    improved = False
    it += 1
    for fnet in list(failed):
        if time.time() - t0 > T_BUDGET:
            break
        cands = blockers(fnet, done)
        gain = False
        for pnet in cands[:10]:
            if time.time() - t0 > T_BUDGET:
                break
            saved = done.get(pnet)
            if saved is None:
                continue
            del done[pnet]
            rebuild(done)
            got, why = try_net(fnet)
            if got is None:
                done[pnet] = saved
                rebuild(done)
                continue
            # fnet fits; try to put the ripped net back
            done[fnet] = got
            idx.add_plan(fnet, *got)
            b.commit_plan(*got)
            back, why2 = try_net(pnet)
            if back is not None:
                done[pnet] = back
                idx.add_plan(pnet, *back)
                b.commit_plan(*back)
                failed.remove(fnet)
                print('  [%d] swap %s <-> %s OK -> %d routed' % (
                    it, fnet.split('/')[-1], pnet.split('/')[-1], len(done)), flush=True)
                gain = True
                improved = True
                break
            # keep fnet, drop pnet permanently for now
            failed.remove(fnet)
            if pnet not in failed:
                failed.append(pnet)
            print('  [%d] %s routed; %s displaced -> %d routed' % (
                it, fnet.split('/')[-1], pnet.split('/')[-1], len(done)), flush=True)
            gain = True
            improved = True
            break
        if gain:
            continue

print('\n=== FINAL: routed %d / %d  (%.0fs)' % (len(done), len(targets), time.time() - t0), flush=True)
print('FAILED(%d): %s' % (len(failed), ','.join(failed)), flush=True)

# independent re-verification of the whole plan on a fresh board
b.reset_occupancy()
idx.reset_plan()
okv = []
for net, (lines, vias) in done.items():
    idx.add_plan(net, lines, vias)
for net, (lines, vias) in done.items():
    if not idx.connectivity(net, lines, vias):
        print('VERIFY conn FAIL', net, flush=True)
        continue
    bad = idx.check(net, lines, vias)
    if bad:
        print('VERIFY clearance FAIL', net, bad[:3], flush=True)
        continue
    okv.append(net)
print('verified %d / %d nets clean' % (len(okv), len(done)), flush=True)

plan = []
for net in targets:
    if net not in okv:
        continue
    lines, vias = done[net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
meta = {'routed': len(okv), 'targets': len(targets),
        'failed': [n for n in targets if n not in okv],
        'lines': sum(len(done[n][0]) for n in okv),
        'vias': sum(len(done[n][1]) for n in okv),
        'sec': round(time.time() - t0, 1)}
json.dump(meta, open(OUT.replace('.json', '_meta.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote %s (%d nets, %d lines, %d vias)' % (
    OUT, len(plan), meta['lines'], meta['vias']), flush=True)
