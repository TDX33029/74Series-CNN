#!/usr/bin/env python3
import json

p = 'tools/routing_batch/applied_status.json'
d = json.load(open(p, encoding='utf-8'))
d['B10-2_ARGMAX'] = {
    'status': 'partial_success_violation_nets_left_to_user',
    'reason': '35批全部成功(17/30拆单网批重跑)，217目标网中214网连通；SCORE19/DATA7同网过孔重叠+SCORE_L2板框近似共7项Clearance，仅回退这3网使Clearance=0，留待用户手动处理；SCORE19有18个孤立Teardrop幽灵对象',
    'signal_unconn_before': 605,
    'signal_unconn_after': 105,
    'nets_applied': 214,
    'clearance': 0,
    'fixed_objects_intact': True,
    'saved': True,
    'evidence': 'tools/routing_batch/applied/B10-2_ARGMAX/_CLEANUP_REPORT.md',
}
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('updated B10-2_ARGMAX, total entries', len(d))
