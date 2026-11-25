#!/usr/bin/env python3
import json

p = 'tools/routing_batch/applied_status.json'
d = json.load(open(p, encoding='utf-8'))
d['B04-1_CONV1'] = {
    'status': 'deepseek_partial_success',
    'reason': 'DeepSeek用export-dsn取得真实板框(登ie bbox虚假外扩5mil是上次失败根因)，内缩30mil重规划，8/9网布通，信号未连接26->2(仅C1_ACC21两焊盘：一为物理无出线通道，一为DRC对旋转ELLIPSE通孔焊盘误判但net-path证明连通)，Clearance=0，固定对象零变动',
    'signal_unconn_before': 26,
    'signal_unconn_after': 2,
    'nets_applied': 8,
    'clearance': 0,
    'fixed_objects_intact': True,
    'saved': True,
    'evidence': 'tools/routing_batch/applied/B04-1_CONV1/_RETRY2_REPORT.md',
}
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('B04-1 updated; entries:', len(d))
