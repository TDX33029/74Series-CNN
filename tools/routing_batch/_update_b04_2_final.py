#!/usr/bin/env python3
import json

p = 'tools/routing_batch/applied_status.json'
d = json.load(open(p, encoding='utf-8'))
d['B04-2_CONV1'] = {
    'status': 'deepseek_layout_fix_success',
    'reason': 'DeepSeek按B06-2已验证列坐标平移25片DIP(TH Pad Clearance 151->0，额外修正U7186)，再按真实板框分32批重布183网；信号未连接940->106(40个unreachable网+电源网留用户)，Clearance=0；非DIP固定对象(LED/Q/R/RP/J/板框)零变动，DIP位移属本任务授权',
    'signal_unconn_before': 940,
    'signal_unconn_after': 106,
    'nets_applied': 183,
    'clearance': 0,
    'fixed_objects_intact': True,
    'saved': True,
    'evidence': 'tools/routing_batch/applied/B04-2_CONV1/_RETRY_LAYOUT_REPORT.md',
}
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('B04-2 updated; entries', len(d))
