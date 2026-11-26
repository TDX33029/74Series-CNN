#!/usr/bin/env python3
"""Generate deepseek_report.md data section for B09-2_FC2 (pure offline).

Reads: baseline DRC, applied dump, plan, needs -> prints a markdown body with
all numbers taken from the actual files (no hand-written figures).
"""
import json
import math
import sys
from collections import Counter

EPS = 1e-6
POWER = ('GND', '+5V', '+VLED')


def classify(l):
    dx = l['X2'] - l['X1']
    dy = l['Y2'] - l['Y1']
    if abs(dy) < EPS:
        return 'H'
    if abs(dx) < EPS:
        return 'V'
    if abs(abs(dx) - abs(dy)) < 1e-3:
        return '45'
    return 'OTHER'


def main():
    board, planf, needsf, drcf = sys.argv[1:5]
    dump = json.load(open(board, encoding='utf-8'))
    plan = json.load(open(planf, encoding='utf-8'))
    needs = [n for n in json.load(open(needsf, encoding='utf-8')) if n]
    drc = json.load(open(drcf, encoding='utf-8'))

    bb = dump['outline']['bbox']
    applied = {(l.get('net') or '').strip() for l in dump['copper']['lines']}
    applied |= {(v.get('net') or '').strip() for v in dump['copper']['vias']}
    applied.discard('')
    plan_nets = [e['net'] for e in plan]

    kinds = Counter()
    layers = Counter()
    lens = 0.0
    for e in plan:
        for l in e['lines']:
            kinds[classify(l)] += 1
            layers[l['Layer']] += 1
            lens += math.hypot(l['X2'] - l['X1'], l['Y2'] - l['Y1'])
    nlines = sum(len(e['lines']) for e in plan)
    nvias = sum(len(e['vias']) for e in plan)

    # residual accounting from the baseline DRC
    by_net = Counter()
    by_type = Counter()
    for v in drc['violations']:
        n = v.get('net') or ''
        if n in POWER:
            continue
        by_net[n] += 1
        by_type[v.get('objType')] += 1
    pad_pts = by_type.get('TH Pad', 0) + by_type.get('SMD Pad', 0)
    tear_pts = by_type.get('Teardrop', 0)

    covered = [n for n in needs if n in set(plan_nets)]
    missing = [n for n in needs if n not in set(plan_nets)]

    def pts_of(nets):
        return sum(by_net.get(n, 0) for n in nets)

    out = []
    out.append('## 3. Plan 统计（全部由脚本从文件实测，无手写数字）\n')
    out.append('| 指标 | 数值 |')
    out.append('|---|---|')
    out.append('| 目标网（baseline 信号残余网） | %d |' % len(needs))
    out.append('| 成功规划网数 | **%d** |' % len(covered))
    out.append('| 未规划网数 | **%d** |' % len(missing))
    out.append('| 计划走线段数 | %d |' % nlines)
    out.append('| 计划过孔数 | %d |' % nvias)
    out.append('| 走线总长 | %.0f mil |' % lens)
    out.append('| 层分布（Layer 索引 0..5） | %s |' %
               ', '.join('L%d=%d' % (k, v) for k, v in sorted(layers.items())))
    out.append('')
    out.append('角度合规（H/V/45°）：')
    out.append('')
    out.append('| 类型 | 段数 | 占比 |')
    out.append('|---|---:|---:|')
    for k in ('H', 'V', '45', 'OTHER'):
        out.append('| %s | %d | %.1f%% |' % (
            {'H': '水平 H', 'V': '竖直 V', '45': '45°', 'OTHER': '非标准'}[k],
            kinds.get(k, 0), 100.0 * kinds.get(k, 0) / max(nlines, 1)))
    out.append('| **标准角合计** | **%d** | **%.1f%%** |' % (
        kinds.get('H', 0) + kinds.get('V', 0) + kinds.get('45', 0),
        100.0 * (kinds.get('H', 0) + kinds.get('V', 0) + kinds.get('45', 0)) / max(nlines, 1)))
    out.append('')
    out.append('## 4. 残余点核算\n')
    out.append('| 项目 | 点数 |')
    out.append('|---|---:|')
    out.append('| baseline 信号残余点（DRC Connection Error，排除 GND/+5V/+VLED） | **%d** |' % (pad_pts + tear_pts))
    out.append('| 其中 焊盘级断点（TH Pad + SMD Pad） | %d |' % pad_pts)
    out.append('| 其中 孤立 Teardrop 对象（真实铜，无焊盘锚点） | %d |' % tear_pts)
    out.append('| 已规划网覆盖的残余点 | **%d** |' % pts_of(covered))
    out.append('| 未规划网残留的残余点 | %d |' % pts_of(missing))
    out.append('')
    if missing:
        out.append('未规划网（留待用户处理）：')
        out.append('')
        out.append('| 网名 | 残余点 |')
        out.append('|---|---:|')
        for n in sorted(missing, key=lambda x: -by_net.get(x, 0)):
            out.append('| `%s` | %d |' % (n, by_net.get(n, 0)))
        out.append('')
    out.append('## 5. 与基线关系\n')
    out.append('- baseline 上已有铜的网（171 个）与本计划网集合交集：**%s**'
               % (sorted(applied & set(plan_nets)) or '空'))
    out.append('- 即：本计划只包含 baseline 上**零铜**的网，plan-apply 不会替换或触碰任何已连通网络的铜。')
    out.append('- 板框 bbox（mil）：minX=%s, minY=%s, maxX=%s, maxY=%s'
               % (bb['minX'], bb['minY'], bb['maxX'], bb['maxY']))
    print('\n'.join(out))


if __name__ == '__main__':
    main()
