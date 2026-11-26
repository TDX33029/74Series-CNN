#!/usr/bin/env python3
"""Route the nets missing from the merged candidate set (offline)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'

base = json.load(open(WORK + '/run_hubs.json', encoding='utf-8'))
targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
have = set(e['net'] for e in base)
missing = [n for n in targets if n not in have]
print('base %d, missing %d' % (len(have), len(missing)), flush=True)
dump = json.load(open(BOARD, encoding='utf-8'))
r = Router6(dump, verbose=False)
for e in base:
    r.plan[e['net']] = {'width': e.get('width', 5.0), 'lines': e['lines'],
                        'vias': e['vias']}
r.rebuild_new()
for net in missing:
    t = time.time()
    ok, why, st = r.route_net(net, max_states=2500000, hw=1.15, via_cost=130.0,
                              root_tries=4)
    print('%-34s %-4s %-12s st=%8d %5.1fs' %
          (net.replace('/B08_S09_FC1/', ''), 'OK' if ok else 'FAIL', why, st,
           time.time() - t), flush=True)
    if not ok:
        r.drop_net(net)
r.dump_plan(WORK + '/plan_hubs_plus.json')
print('nets %d -> plan_hubs_plus.json' % len(r.plan), flush=True)
