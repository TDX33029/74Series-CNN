#!/usr/bin/env python3
"""把 47 板真实验收状态回填 BOARD_PROCESS_ORDER.json。"""
import json, sys, datetime
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

P = 'BOARD_PROCESS_ORDER.json'
d = json.load(open(P, encoding='utf-8'))

# 4 失败板(多次失败已回滚,留待统一特殊处理)
FAILED = {
    'B04-2_CONV1': 'tools/b04_batch/applied/B04-2_FAILURE_RECORD.md',
    'B06-3_CONV2': 'tools/B06_batch/applied/B06-3_FAILURE_RECORD.md',
    'B06-4_CONV2': 'tools/B06_batch/applied/B06-4_FAILURE_RECORD.md',
    'B06-5_CONV2': 'tools/B06_batch/applied/B06-5_FAILURE_RECORD.md',
}
# 本次新落地(相对旧文件)
NEW_DONE = {
    'B08-4_FC1': '31U 9列不等距(间距反推,x373~3367)+21LED+20Q/40R背面; '
                '真DRC=9对Clearance经v3重排清零,Clearance=0;',
}

# 汇总所有板
allboards = {}
for x in d['done']:
    allboards[x['board']] = x
for x in d['queue']:
    allboards.setdefault(x['board'], x)
    allboards[x['board']].update(x)

# 更新 done 数组: 全部成功板(排除失败板),统一 done-verified
new_done = []
for name, x in allboards.items():
    if name in FAILED:
        continue
    x['status'] = 'done-verified'
    if name in NEW_DONE:
        x['summary'] = NEW_DONE[name]
    new_done.append(x)

# 更新 queue: 仅保留失败板(标记 failed-pending-special-handling)+ B08-4若原本在queue
new_queue = []
for name in FAILED:
    x = dict(allboards.get(name, {'board': name}))
    x['board'] = name
    x['status'] = 'failed-pending-special-handling'
    x['note'] = '多次阶段2/3失败已回滚到基线(真DRC=0),留待后续统一特殊处理; 失败记录:' + FAILED[name]
    new_queue.append(x)

d['done'] = new_done
d['queue'] = new_queue
d['updated'] = datetime.date.today().isoformat()
d['next'] = '无待处理板; 4板失败待用户统一特殊处理'

json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('done=%d queue=%d' % (len(new_done), len(new_queue)))
print('done板:', [x['board'] for x in new_done])
print('failed板:', [x['board'] for x in new_queue])
