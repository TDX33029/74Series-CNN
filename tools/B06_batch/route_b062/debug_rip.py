import json, sys, time
sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, 'tools/B06_batch/route_b062')
from route_driver import box_counts

d = json.load(open('tools/B06_batch/route_b062/B06-2_clean.json', encoding='utf-8'))
r = m.Router(d)
g = r.net_order(); right = g['right']
target = '$5N8136'; idx = right.index(target)
for n in right[:idx]:
    r.route_net(n)
print('pre tracks', r.stats['tracks'], 'vias', r.stats['vias'])
print('blockers', box_counts(r, target).most_common(10))
cand = [x for x, c in box_counts(r, target).most_common() if x not in ('GND','+5V','+VLED')]
for k in (1,2,3,4,6):
    ripped=[]
    for b in cand[:k]:
        if b in r.plan:
            r.remove_net(b); ripped.append(b)
    t=time.time(); ok,why=r.route_net(target, max_states=1500000)
    print('k=%d ripped=%s -> %s %s %.1fs' % (k, ripped, ok, why, time.time()-t), flush=True)
    if ok:
        print('rerouting ripped:')
        for b in ripped:
            ok2,why2=r.route_net(b, max_states=1500000)
            print('   ', b, ok2, why2)
        break
