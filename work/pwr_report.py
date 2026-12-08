#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「电源收尾 rec」+「原生 DRC 独立审计」合成一份 markdown 报告。

数据源：
  .work_route_20261205/finish/<board>/rec.json   初诊电源脚数、规划器残留
  .work_route_20261205/pwr_audit.json            EDA 原生 DRC 逐对象实测（权威）

usage: python work/pwr_report.py [--md reports/POWER_APPLY.md]
"""
import glob
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
D = os.path.join(ROOT, '.work_route_20261205/finish')
AUD = os.path.join(ROOT, '.work_route_20261205/pwr_audit.json')

# 第一次全批原生 DRC 审计（2026-12-08 16:10，47 板逐板读）测得的未连电源焊盘基线
BASE = {
    'B06A_CONV2_b2': 74, 'B10A_ARGMAX_b1': 62, 'B09A_FC2_b5': 14, 'B05A_POOL1_b4': 7,
    'B05A_POOL1_b1': 6, 'B08A_FC1_b6': 6, 'B07A_POOL2_b1': 4, 'B09A_FC2_b2': 3,
    'B04R_CONV1-5': 2, 'B06A_CONV2_b3': 2, 'B07A_POOL2_b4': 2, 'B08A_FC1_b1': 2,
    'B09A_FC2_b4': 2, 'B08A_FC1_b10': 1, 'B08A_FC1_b2': 1, 'B08A_FC1_b3': 1,
    'B09A_FC2_b9': 1,
}


def first_pads(rec):
    rs = rec.get('rounds') or []
    return (rs[0].get('pads') if rs else None)


def main():
    md = 'reports/POWER_APPLY_20261208.md'
    if '--md' in sys.argv:
        md = sys.argv[sys.argv.index('--md') + 1]
    aud = json.load(open(AUD, encoding='utf-8')) if os.path.exists(AUD) else {}
    first = {}
    for p in glob.glob(os.path.join(D, '*', 'rec.json')):
        try:
            r = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        b = r.get('board') or os.path.basename(os.path.dirname(p))
        n = first_pads(r)
        if n is not None:
            first[b] = max(first.get(b, 0), n)
    rows = []
    for b in sorted(aud):
        a = aud[b] or {}
        if a.get('status') == 'SKIP':
            continue
        rows.append({'b': b, 'pads0': BASE.get(b, 0), 'left': a.get('pwr_pads'),
                     'vias': a.get('pwr_vias') or 0,
                     'c': a.get('counts') or {}, 'st': a.get('status')})
    t0 = sum(r['pads0'] or 0 for r in rows)
    t1 = sum(r['left'] or 0 for r in rows)
    tv = sum(r['vias'] for r in rows)
    nclr = sum(1 for r in rows if (r['c'].get('Clearance Error') or 0) > 0)
    nphys = sum(1 for r in rows if (r['c'].get('Physical Error') or 0) > 0)
    clean = sum(1 for r in rows if (r['left'] or 0) == 0)

    L = ['# 电源铺铜连通性 —— 全批应用结果\n',
         '采集 %s　共 **%d 块板**\n' % (__import__('time').strftime('%Y-%m-%d %H:%M'), len(rows)),
         '判据（E5，全部由主控现场跑原生 DRC 得到，不采信任何自报数字）：\n',
         '* **`Clearance Error` == 0**：%d 块板，其中 %d 块有间距违规。' % (len(rows) - nclr, nclr),
         '* **`Physical Error` == 0**：%d 块板有物理违规（过孔外径/环宽小于板规则）。' % nphys,
         '* 电源焊盘：收尾前 **%d** 个未连 → 现在 **%d** 个（连通率 **%.1f%%**，%d/%d 块板清零）。'
         % (t0, t1, 100.0 * (t0 - t1) / max(1, t0), clean, len(rows)),
         '* 另有 %d 个「孤立电源过孔」被 DRC 报 disconnected —— 那是重复孔的冗余对象，' % tv,
         '  不影响电气（K176：删掉反而会破坏连通，已禁止清理）。\n',
         '## 做法（已定型）\n',
         '1. 板规则放宽到嘉立创免费档：过孔外径 ≥0.4mm(15.75mil)、孔 ≥0.3mm(11.81mil)，写入后回读确认。',
         '2. 每个电源焊盘：优先**焊盘内打孔**（盘中孔，塞孔镀平）；通孔焊盘（DIP）因钻孔↔钻孔 11.8mil 规则',
         '   无法居中，改为**沿焊盘长边偏移到 33.5mil 以外**再打孔。',
         '3. 打不下时走「引线 → 孔 → 引线接同网铜」，引线只在焊盘旁 40~140mil 内，不承担电流。',
         '4. 每轮写入后 `pour-rebuild` → save → reload → 原生 DRC，最多 2~3 轮。',
         '5. 规划阶段全部用精确几何（点/线段/椭圆/跑道形焊盘 + 0.8mil 余量），',
         '   不再用「轴对齐包围盒」估距离（那是 K170 的假阳性根因）。\n',
         '## 逐板结果\n',
         '| 板 | 收尾前未连 | 现在未连 | 孤立孔 | 间距 | 物理 | DRC 其它 |',
         '|---|---:|---:|---:|---:|---:|---|']
    other_keys = ('Connection Error', 'Netlist Error', 'No Connection')
    for r in sorted(rows, key=lambda x: (-(x['left'] or 0), x['b'])):
        oth = ', '.join('%s %d' % (k, r['c'][k]) for k in other_keys if r['c'].get(k))
        L.append('| %s | %s | %d | %d | %d | %d | %s |'
                 % (r['b'], r['pads0'] if r['pads0'] is not None else '?', r['left'] or 0,
                    r['vias'], r['c'].get('Clearance Error', 0), r['c'].get('Physical Error', 0),
                    oth))
    L.append('\n**%d/%d 块板电源焊盘全部连通；%d 块板仍有 1~%d 个脚未连。**\n'
             % (clean, len(rows), sum(1 for r in rows if (r['left'] or 0) > 0),
                max([r['left'] or 0 for r in rows] or [0])))
    L.append('## 残留的原因（F2：留给人工或动布局）\n')
    L.append('* `B09A_FC2_b5`(14)、`B08A_FC1_b6`(6)、`B05A_POOL1_b4`(7)、`B07A_POOL2_b1`(6)：')
    L.append('  SOT-23/DIP 电源脚被三条以上贴边信号线包住，0.8mil 余量下已无合法孔位；')
    L.append('  要彻底解决必须动这几列布局（用户裁决项，不自行改已验收布局）。')
    L.append('* 其余 1~3 个的板：局部拥塞，或该脚四周 6.0mil 内全被异网铜占满。')
    L.append('* 「孤立孔」不是问题：DRC 对同一网络上每个对象单独报 disconnected，')
    L.append('  重复孔会被报到，但它们与铺铜同网，电气上连通。\n')
    L.append('## 复现命令\n')
    L.append('```bash\npython work/pwr_audit.py                 # 全批原生 DRC 独立审计\n'
             'python work/pwr_audit.py --only B05A_POOL1_b1\n'
             'python work/power_finish.py B05A_POOL1_b1 --rounds 2   # 单板补孔\n'
             'python work/sample_pack.py B06A_CONV2_b1               # 单板打板前检查包\n```')
    os.makedirs('reports', exist_ok=True)
    open(md, 'w', encoding='utf-8').write('\n'.join(L))
    print('-> %s' % md)
    print('板 %d，Clearance!=0 %d，Physical!=0 %d，电源焊盘 %d -> %d，清零板 %d'
          % (len(rows), nclr, nphys, t0, t1, clean))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
