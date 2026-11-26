"""Finalize: reproduce the best deterministic pass (short order, 2.5 mil, 400 mil
window) and write the deliverables.

Writes:
  tools/routing_batch/plans/B09-3_FC2/deepseek_plan.json
  tools/routing_batch/plans/B09-3_FC2/_deepseek_meta.json   (per-net detail)
"""
import json, sys, time, os
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
BRIEF = 'tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json'
OUTDIR = 'tools/routing_batch/plans/B09-3_FC2'
STEP = 2.5
PAD_MARGIN = 400.0
MAX_STATES = 1_500_000

os.makedirs(OUTDIR, exist_ok=True)
t0 = time.time()
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open(BRIEF, encoding='utf-8'))
targets = brief['needs_unplanned']

b = core.Board(dump, step=STEP)
idx = core.ExactIndex(b)
print('grid %dx%d step %.2f  init %.1fs' % (b.nx, b.ny, STEP, time.time() - t0), flush=True)


def span(net):
    ps = b.by_net[net]
    return (max(p.x for p in ps) - min(p.x for p in ps)) + \
           (max(p.y for p in ps) - min(p.y for p in ps))


order = sorted(targets, key=lambda n: (len(b.by_net[n]), span(n)))
done, failed = {}, []
rejects = {}
for i, net in enumerate(order):
    ts = time.time()
    r = core.NetRouter(b, net, pad_margin=PAD_MARGIN)
    ok, res = r.route(max_states=MAX_STATES)
    if not ok:
        failed.append(net)
        print('[%2d] %-34s FAIL:%s %.1fs' % (i + 1, net, res.get('why'), time.time() - ts), flush=True)
        continue
    lines, vias = res['lines'], res['vias']
    conn = idx.connectivity(net, lines, vias)
    bad = idx.check(net, lines, vias)
    if not conn or bad:
        rejects[net] = {'conn': conn, 'viol': len(bad), 'sample': bad[:3]}
        failed.append(net)
        print('[%2d] %-34s REJECT conn=%s viol=%d %.1fs' % (
            i + 1, net, conn, len(bad), time.time() - ts), flush=True)
        continue
    done[net] = (lines, vias)
    idx.add_plan(net, lines, vias)
    b.commit_plan(lines, vias)

print('\n=== routed %d / %d  (%.0fs)' % (len(done), len(targets), time.time() - t0), flush=True)
print('FAILED %d: %s' % (len(failed), ','.join(failed)), flush=True)

# ---- independent final re-verification on a clean index
idx.reset_plan()
for n, (lines, vias) in done.items():
    idx.add_plan(n, lines, vias)
verified = []
for n, (lines, vias) in done.items():
    if idx.connectivity(n, lines, vias) and not idx.check(n, lines, vias):
        verified.append(n)
    else:
        print('FINAL VERIFY FAIL', n, flush=True)
print('final verified clean: %d / %d' % (len(verified), len(done)), flush=True)

plan = []
for net in targets:
    if net not in verified:
        continue
    lines, vias = done[net]
    plan.append({'net': net, 'width': 10.0,
                 'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                            'X2': float(x2), 'Y2': float(y2)} for (l, x1, y1, x2, y2) in lines],
                 'vias': [[float(x), float(y)] for (x, y) in vias],
                 'failed': False})
out = os.path.join(OUTDIR, 'deepseek_plan.json')
json.dump(plan, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
power = {'GND', '+5V', '+VLED'}
assert not any(e['net'] in power for e in plan), 'power net present!'
meta = {
    'step_mil': STEP, 'pad_margin_mil': PAD_MARGIN, 'order': 'short',
    'targets': len(targets), 'routed': len(verified),
    'failed': [n for n in targets if n not in verified],
    'rejects': rejects,
    'lines': sum(len(done[n][0]) for n in verified),
    'vias': sum(len(done[n][1]) for n in verified),
    'sec': round(time.time() - t0, 1),
}
json.dump(meta, open(os.path.join(OUTDIR, '_deepseek_meta.json'), 'w', encoding='utf-8'),
          indent=1, ensure_ascii=False)
print('wrote %s (%d nets, %d lines, %d vias)' % (
    out, len(plan), meta['lines'], meta['vias']), flush=True)
