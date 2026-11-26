import json, sys, time
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
t0 = time.time()
b = ds_router.Board(dump, step=5.0)
print('board init %.1fs grid %dx%d pads %d' % (time.time()-t0, b.nx, b.ny, len(b.pads)))

nets = sys.argv[1].split(',') if len(sys.argv) > 1 else targets[:3]
mx = int(sys.argv[2]) if len(sys.argv) > 2 else 2000000
for net in nets:
    r = ds_router.NetRouter(b, net)
    t0 = time.time()
    ok, res = r.route(max_states=mx)
    if ok:
        print('%-32s OK lines=%d vias=%d %.1fs' % (net, len(res['lines']), len(res['vias']), time.time()-t0))
    else:
        print('%-32s FAIL %s %.1fs' % (net, res, time.time()-t0))
