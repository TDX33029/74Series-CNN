#!/usr/bin/env python3
"""Build final SUMMARY.md from applied_status.json and per-board evidence."""
import json
import os
from collections import Counter

BASE = 'tools/routing_batch'
st = json.load(open(os.path.join(BASE, 'applied_status.json'), encoding='utf-8'))
idx = json.load(open(os.path.join(BASE, 'data', 'board_index.json'), encoding='utf-8'))
q = json.load(open(os.path.join(BASE, 'apply_queue.json'), encoding='utf-8'))
lock_path = os.path.join(BASE, '.run_lock')
if not os.path.exists(lock_path):
    import glob
    done = sorted(glob.glob(lock_path + '.done_*'))
    lock = json.load(open(done[-1], encoding='utf-8')) if done else {}
else:
    lock = json.load(open(lock_path, encoding='utf-8'))

need = [b['board'] for b in q]
no_need = [x for x in idx if isinstance(x, dict) and not x.get('needs_route')
           and (x.get('board') or x.get('name'))]
# normalize board_index entries
idxmap = {}
for x in idx:
    if isinstance(x, dict):
        n = x.get('board') or x.get('name')
        if n:
            idxmap[n] = x

cats = Counter(v['status'] for v in st.values())
full_success = {'success', 'success_after_fix', 'success_with_teardrop_artifacts',
                'success_with_two_split_retries'}
partial = {k for k in cats if k.startswith('partial_success')}
n_full = sum(cats[k] for k in full_success if k in cats)
n_partial = sum(cats[k] for k in partial)
n_failed = cats.get('failed', 0)
n_blocked = cats.get('blocked_left_to_user', 0)

before_total = sum(v.get('signal_unconn_before', 0) for v in st.values()
                   if v.get('signal_unconn_before') is not None)
after_total = sum(v.get('signal_unconn_after', 0) for v in st.values()
                  if v.get('signal_unconn_after') is not None)
nets_applied = sum(v.get('nets_applied', 0) for v in st.values())

lines = []
A = lines.append
A('# 74CNN-BRD 全板手动布线批处理总结')
A('')
A('- 工程：74CNN-BRD，工程 UUID `86c1d8c59be2462ebb49fab075a5c297`')
A('- 触发：`config.inf` == `isCompleted=1;`（未修改该文件），configMtime `%s`' % lock.get('configMtime'))
A('- 运行锁：`tools/routing_batch/.run_lock`（本次运行结束后释放）')
A('- 全程仅用 `pcb plan-apply`（显式坐标队列），未用 autoroute / route-short / GUI 自动布线')
A('')
A('## 一、总体结果')
A('')
A('| 项目 | 数量 |')
A('|---|---:|')
A('| 全工程 PCB | 47 |')
A('| 无需布线（基线无信号未连接） | 14 |')
A('| 需布线（有信号未连接点） | 33 |')
A('| 需布线板中：完全成功 | %d |' % n_full)
A('| 需布线板中：部分成功（违规网留用户） | %d |' % n_partial)
A('| 需布线板中：失败回滚 | %d |' % n_failed)
A('| 需布线板中：跳过/留用户（基线 Clearance 等） | %d |' % n_blocked)
A('| 已成功应用的网络总数 | %d |' % nets_applied)
A('| 各板信号未连接点合计（应用前→终检） | %d → %d |' % (before_total, after_total))
A('')
A('> 注：各板终检残余分为三类，均按用户「无法走线的交给我处理」约定保留：')
A('> 1. 离线规划阶段未解出的网络（unreachable / states 预算）；')
A('> 2. 电源网 GND / +5V / +VLED（默认不布，交用户手动处理）；')
A('> 3. 与 AABB 板框近似、同网过孔重叠、网间间距冲突相关的违规网（已定向回退，避免 DRC Clearance）。')
A('')
A('## 二、逐板状态')
A('')
A('| 板 | 状态 | 信号未连接(前→后) | 应用网数 | Clearance |')
A('|---|---|---:|---:|---:|')
for n in sorted(st):
    v = st[n]
    A('| %s | %s | %s → %s | %s | %s |' % (
        n, v['status'], v.get('signal_unconn_before', '-'),
        v.get('signal_unconn_after', '-'), v.get('nets_applied', '-'),
        v.get('clearance', '-')))
A('')
A('## 三、例外与注意事项')
A('')
A('- **B04-1_CONV1**：主流程因 AABB 板框近似产生 3 项 Clearance 完整回滚；DeepSeek 追加用 `export-dsn` 取得真实板框、内缩 30mil 重规划，8/9 网布通，信号 26→2，Clearance=0。剩余 C1_ACC21 两焊盘留用户。')
A('- **B04-2_CONV1**：基线 TH Pad Clearance 151（芯片排布过密）；DeepSeek 追加参照 B06-2 已验证列坐标平移 25 片 DIP 使 Clearance 归零，再分 32 批重布 183 网，信号 940→106，Clearance=0；40 个 unreachable/电源网留用户。')
A('- **B09-2_FC2**：DeepSeek 计划因 199 项 Clearance（24 项真短路）被否决并整体回滚；回滚误删健康泪滴致 1 点 U9285_3 残差。用户后续修复清空全部 103 个孤立 Teardrop Connection Error（泪滴假象），权威 DRC total 403→313、信号 262→172 点/63 网、Clearance=0，铜线/过孔与基线哈希逐对象一致、固定对象全等。剩余 U9285_3 为 TH Pad disconnected（非泪滴对象），交用户确认。')
A('- **B03-4_MEMORY**：规划为空（0 网），未应用。')
A('- **B09-3_FC2**：首次因遗漏层叠升级（copperLayers=2 但 plan 含 1253 条内层线）导致 80 网断线；升级 6 层修复后，DeepSeek 又定位旧路由器焊盘掩膜 13mil 过保守（实测仅需 10.98mil）导致 78 网假性 unreachable，按实测规则重规划；门禁 PASS 后独占 EDA 应用 46 网，信号 203→108 点/80→34 网，Clearance=0；3 网因基线幽灵泪滴 0mm 碰撞及过孔距板框回退，未删基线泪滴。')
A('- **泪滴（Teardrop）假象**：B03-3、B06-1、B06-6、B06-3、B12-1 等板的部分残余 Connection Error 全为孤立 Teardrop 对象；相关焊盘经几何/网络路径复核已连通，按约定不再重试。')
A('- **AABB 板框近似**：全部 47 板 dump 的 outline 均为 bbox 近似（`unexpected-start:R`），离线路由器按矩形判断板边，部分真实板框缺口处走线会触发 Clearance；相关网已定向回退，留用户手动处理。')
A('- **B09-1_FC2**：终检 122 项网间间距违规（真实短路风险），按冲突图最小顶点覆盖分两轮回退 9 网，Clearance 归零。')
A('- **B08-3_FC1**：DeepSeek 离线规划冻结 42 网快照、门禁 PASS 后分 8 批应用；40 网落地，2 网（FC_MEM_STAT_NWE/FC_P1_15）因基线幽灵泪滴 0mm/0.089mm 冲突仅 rip-up 触发网跳过（泪滴未删）；信号 216→156 点/80→40 网，Clearance=0，固定对象零变动。')
A('')
A('## 四、证据')
A('')
A('- 每板原始 DRC / dump / apply 日志：`tools/routing_batch/applied/<板名>/`')
A('- 规划文件与自检：`tools/routing_batch/plans/<板名>/`')
A('- 逐板状态：`tools/routing_batch/applied_status.json`')
A('')
open(os.path.join(BASE, 'SUMMARY.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

# trigger_state
ts = {
    'status': 'success',
    'configMtime': lock.get('configMtime'),
    'finishedAtEpoch': lock.get('heartbeat'),
    'boardsTotal': 47,
    'boardsNoRoute': 14,
    'boardsNeedRoute': len(need),
    'boardsFullSuccess': n_full,
    'boardsPartialSuccess': n_partial,
    'boardsFailedRolledBack': n_failed,
    'boardsBlockedLeftToUser': n_blocked,
    'netsApplied': nets_applied,
    'signalUnconnectedBefore': before_total,
    'signalUnconnectedAfter': after_total,
    'note': '只处理 config.inf==isCompleted=1; 的本次触发；config.inf 未被修改',
}
json.dump(ts, open(os.path.join(BASE, 'trigger_state.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
print('SUMMARY.md and trigger_state.json written')
print(json.dumps(ts, ensure_ascii=False, indent=1))
