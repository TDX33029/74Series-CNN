import faulthandler, json, sys, time
sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
faulthandler.dump_traceback_later(15, repeat=True)
d = json.load(open('tools/B06_batch/route_b062/B06-2_clean.json', encoding='utf-8'))
r = m.Router(d, verbose=True)
g = r.net_order()
nets = (g['global'] + g['bus5'])[:3]
for n in nets:
    t = time.time()
    print('ROUTE', n, flush=True)
    ok, why = r.route_net(n, max_states=200000)
    print('  ->', ok, why, '%.1fs' % (time.time() - t), flush=True)
