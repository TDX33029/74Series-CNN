#!/usr/bin/env python3
import json
import os

p = 'tools/routing_batch/applied_status.json'
d = json.load(open(p, encoding='utf-8'))
d['B12-1_HOSTIO'] = {
    'status': 'success_with_teardrop_artifacts',
    'reason': '3网应用成功；基线信号20中18项为Teardrop，终检17项全为Teardrop假象(H_MEM_SEL4清零、LOAD_EN 2、MEM_SEL3 11为泪滴重分布非真实断网)，Clearance=0，固定对象零变动',
    'signal_unconn_before': 20,
    'signal_unconn_after': 17,
    'nets_applied': 3,
    'clearance': 0,
    'fixed_objects_intact': True,
    'saved': True,
    'evidence': 'tools/routing_batch/applied/B12-1_HOSTIO/_REPORT.md',
}
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('total applied_status entries:', len(d))
# classify
from collections import Counter
c = Counter(v['status'] for v in d.values())
for k, v in c.most_common():
    print(' ', k, v)
print('sum nets_applied:', sum(v.get('nets_applied', 0) for v in d.values()))
