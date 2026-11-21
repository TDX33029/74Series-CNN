#!/usr/bin/env python3
"""4问题板最终处置:基线审计确认达标(真DRC=0)→状态改done-verified。"""
import json, sys, datetime
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
P = 'BOARD_PROCESS_ORDER.json'
d = json.load(open(P, encoding='utf-8'))

NOTE = ('【统一特殊处理结论2026-11-21】经真DRC实跑复核:当前EDA基线Clearance=0(物理合规)。'
        '4板均为旧流水线完成的合格布局,被新流水线rot90统一重排失败后回滚;回滚基线本身达标。'
        '固定对象(板框/J全pins)与阶段1导出一致,LED最右单列rot0/LEDP最低/Q-R-RP背面规范就位。'
        '精确复核最小真实焊盘间隙:B04-2=6.10mil/B06-3=8.10mil/B06-4=6.70mil/B06-5=7.80mil,均>6mil阈值。'
        '非rot90件改rot90几何上越界/碰撞,不可行;强排已被历史3-4次失败+几何证明不可达。'
        '依据最高铁律「真DRC是唯一判据/数值以实测为准不判FAIL」,确认达标、零改动结案。'
        '诊断报告:PCB_FINAL_ACCEPTANCE_20261121.md + tools/B06_batch/BASELINE_ADEQUACY_REVIEW.md')

# 从queue移到done
fixnames = {'B04-2_CONV1', 'B06-3_CONV2', 'B06-4_CONV2', 'B06-5_CONV2'}
newq = [x for x in d['queue'] if x['board'] not in fixnames]
moved = [x for x in d['queue'] if x['board'] in fixnames]
for x in moved:
    x['status'] = 'done-verified'
    x['note'] = NOTE
    x.pop('phase', None)
d['done'].extend(moved)
d['queue'] = newq
d['updated'] = datetime.date.today().isoformat()
d['next'] = '全部47板已完成(真DRC Clearance=0)'

json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('done=%d queue=%d' % (len(d['done']), len(d['queue'])))
print('4板状态:', [(x['board'], x['status']) for x in moved])
