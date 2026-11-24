import json, sys, time
sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m

d = json.load(open('tools/B06_batch/route_b062/B06-2_clean.json', encoding='utf-8'))
r = m.Router(d, verbose=False)
g = r.net_order()
right = g['right']
target = sys.argv[1]
idx = right.index(target)
print('target index', idx, 'of', len(right))
t0 = time.time()
for n in right[:idx]:
    ok, why = r.route_net(n)
    if not ok:
        print('  pre-fail', n, why)
print('pre-route %.1fs tracks=%d vias=%d' % (time.time() - t0, r.stats['tracks'], r.stats['vias']))
for hw in (1.15, 1.0, 1.3, 1.5):
    for ms in (1500000, 4000000):
        t = time.time()
        ok, why = r.route_net(target, max_states=ms, h_weight=hw)
        print('retry hw=%.2f ms=%d -> %s %s %.1fs tracks=%d' % (hw, ms, ok, why, time.time() - t, r.stats['tracks']))
        if ok:
            sys.exit(0)
