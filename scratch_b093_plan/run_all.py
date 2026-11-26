import json, sys, time, math
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'scratch_b093_plan/routed_plan.json'
MX = int(sys.argv[2]) if len(sys.argv) > 2 else 2_000_000
ONLY = sys.argv[3].split(',') if len(sys.argv) > 3 and sys.argv[3] else None

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
if ONLY:
    targets = ONLY

t0 = time.time()
b = ds_router.Board(dump, step=5.0)
print('board grid %dx%d  %.1fs' % (b.nx, b.ny, time.time()-t0), flush=True)

# route in order: 2-pin short nets first, then longer, then multi-pin
def net_span(net):
    ps = b.by_net[net]
    if len(ps) < 2:
        return 0
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs)-min(xs)) + (max(ys)-min(ys))

order = sorted(targets, key=lambda n: (len(b.by_net[n]), net_span(n)))
print('order first 12:', order[:12], flush=True)

plan = {}
stats = []
t_all = time.time()
for i, net in enumerate(order):
    r = ds_router.NetRouter(b, net)
    t1 = time.time()
    ok, res = r.route(max_states=MX)
    dt = time.time() - t1
    if not ok:
        print('[%2d/%d] %-32s FAIL %s %.1fs' % (i+1, len(order), net, res.get('why'), dt), flush=True)
        stats.append({'net': net, 'ok': False, 'why': res.get('why'), 'sec': round(dt, 1)})
        continue
    lines, vias = res['lines'], res['vias']
    plan[net] = {'net': net, 'width': 10.0,
                 'lines': [{'Layer': l, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2}
                           for (l, x1, y1, x2, y2) in lines],
                 'vias': [[x, y] for (x, y) in vias],
                 'failed': False}
    # commit into board occupancy so later nets see this net
    for (l, x1, y1, x2, y2) in lines:
        b.stamp(b.occT[l], x1, y1, x2, y2, ds_router.TRK_M)
        b.stamp(b.occV[l], x1, y1, x2, y2, ds_router.VIA_M)
    for (x, y) in vias:
        rr = int(math.ceil((ds_router.VIA_VIA_M + 3) / b.step))
        ix, iy = b.snap(x, y)
        ix0, ix1 = max(0, ix-rr), min(b.nx-1, ix+rr)
        iy0, iy1 = max(0, iy-rr), min(b.ny-1, iy+rr)
        xs = b.xmin + np.arange(ix0, ix1+1) * b.step
        ys = b.ymin + np.arange(iy0, iy1+1) * b.step
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X-x, Y-y)
        for l in range(ds_router.NL):
            b.occT[l, iy0:iy1+1, ix0:ix1+1][D < ds_router.VIA_M] = 1
            b.occV[l, iy0:iy1+1, ix0:ix1+1][D < ds_router.VIA_VIA_M] = 1
    stats.append({'net': net, 'ok': True, 'lines': len(lines), 'vias': len(vias), 'sec': round(dt, 1)})
    print('[%2d/%d] %-32s OK lines=%4d vias=%2d %.1fs' % (i+1, len(order), net, len(lines), len(vias), dt), flush=True)

okn = sum(1 for s in stats if s['ok'])
print('\n=== routed %d/%d  total %.1fs' % (okn, len(order), time.time()-t_all), flush=True)
failed = [s['net'] for s in stats if not s['ok']]
if failed:
    print('FAILED:', ','.join(failed), flush=True)

out = [plan[n] for n in order if n in plan]
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(stats, open(OUT.replace('.json', '_stats.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote', OUT, len(out), 'nets')
