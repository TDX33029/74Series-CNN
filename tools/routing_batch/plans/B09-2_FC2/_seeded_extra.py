#!/usr/bin/env python3
"""Offline supplemental pass: seed the best plan's copper as protected obstacles,
then route only the remaining nets. No EDA, no autorouter."""
import json
import sys
import time

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m

BASE = 'tools/routing_batch/plans/B09-2_FC2/'

dump = json.load(open('tools/routing_batch/data/B09-2_FC2.json', encoding='utf-8'))
base_plan = json.load(open(BASE + 'plan_alpha.json', encoding='utf-8'))
alt_plan = json.load(open(BASE + 'plan.json', encoding='utf-8'))
base_nets = {e['net'] for e in base_plan}
extra_nets = [e['net'] for e in alt_plan if e['net'] not in base_nets]

r = m.Router(dump)
nseed = r.seed_plan(base_plan)
print('seeded %d copper objects from %d protected nets; extra targets %d' %
      (nseed, len(r.protected), len(extra_nets)), flush=True)

t0 = time.time()
for i, net in enumerate(extra_nets):
    ok, why = r.route_net(net, max_states=1500000)
    print('[%d/%d] %s %s' % (i + 1, len(extra_nets), net, 'OK' if ok else 'FAIL:' + why), flush=True)
print('extra pass %.1fs' % (time.time() - t0), flush=True)

n = r.dump_plan(BASE + 'plan_extra.json')
print('extra plan nets %d' % n, flush=True)

# Merge by net (disjoint by construction); base first.
merged = list(base_plan) + json.load(open(BASE + 'plan_extra.json', encoding='utf-8'))
json.dump(merged, open(BASE + 'plan.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('merged plan nets %d -> plan.json' % len(merged), flush=True)
