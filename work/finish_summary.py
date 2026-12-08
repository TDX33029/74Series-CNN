#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汇总电源收尾结果：逐板「电源焊盘残留 / DRC 类别 / Clearance」表。

读 `.work_route_20261205/finish/<board>/rec.json`，输出 markdown 表 + 统计。
usage: python work/finish_summary.py [--md reports/POWER_FINISH.md]
"""
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
D = os.path.join(ROOT, '.work_route_20261205/finish')
POWER = ('GND', '+5V', '+VLED')


def main():
    md = None
    if '--md' in sys.argv:
        md = sys.argv[sys.argv.index('--md') + 1]
    rows = []
    for b in sorted(os.listdir(D)):
        p = os.path.join(D, b, 'rec.json')
        if not os.path.exists(p):
            continue
        r = json.load(open(p, encoding='utf-8'))
        rs = r.get('rounds') or []
        last = rs[-1] if rs else {}
        left = last.get('left_pads')
        if left is None:
            left = {}
        counts = last.get('counts') or {}
        rows.append({
            'board': b,
            'pads0': (rs[0].get('pads') if rs else 0) or 0,
            'left': sum(left.get(k, 0) for k in POWER) if isinstance(left, dict) else -1,
            'left_detail': left,
            'clr': counts.get('Clearance Error', 0),
            'phys': counts.get('Physical Error', 0),
            'conn': counts.get('Connection Error', 0),
            'orphan': last.get('conn') and
            sum(v for k, v in (last.get('conn') or {}).items() if k in POWER),
            'err': r.get('error'),
        })
    good = [r for r in rows if r['left'] == 0 and not r['clr'] and not r['phys']]
    mid = [r for r in rows if r not in good and (r['left'] > 0 or r['clr'] or r['phys'])]
    print('%-18s %5s %5s %5s %5s %5s  %s' % ('board', '初诊', '余焊盘', '间距', '物理', '余网', '备注'))
    for r in rows:
        print('%-18s %5s %5s %5s %5s %5s  %s'
              % (r['board'], r['pads0'], r['left'], r['clr'], r['phys'],
                 r['orphan'], r['err'] or ''))
    print('\n共 %d 板：清零 %d，仍有焊盘/违规 %d'
          % (len(rows), len(good), len(mid)))
    tot0 = sum(r['pads0'] for r in rows)
    tot1 = sum(max(0, r['left']) for r in rows)
    print('电源焊盘：初诊 %d → 残留 %d' % (tot0, tot1))
    if md:
        L = ['# 电源收尾结果（%s）\n' % os.path.basename(md).replace('.md', ''),
             '| 板 | 初诊电源脚 | 剩余焊盘 | Clearance | Physical | 剩余孤立孔/线 |',
             '|---|---:|---:|---:|---:|---:|']
        for r in rows:
            L.append('| %s | %d | %d | %d | %d | %d |'
                     % (r['board'], r['pads0'], max(0, r['left']), r['clr'],
                        r['phys'], r['orphan'] or 0))
        L.append('\n合计：电源焊盘 %d → %d；清零板 %d / %d。\n'
                 % (tot0, tot1, len(good), len(rows)))
        open(md, 'w', encoding='utf-8').write('\n'.join(L))
        print('markdown ->', md)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
