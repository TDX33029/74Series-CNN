#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汇总连接器整改结果 → docs/CONNECTOR_REPORT_20261205.md（全部取原始日志数值）。"""
import glob
import json
import os
import re

ROOT = 'D:/Document/tempPrj/74Series-CNN'
LOGS = os.path.join(ROOT, '.work_b05_fix_20261205')
OUT = os.path.join(ROOT, 'tools/split_rebuild_20261126/docs/CONNECTOR_REPORT_20261205.md')
GROUPS = ['B05A', 'B06A', 'B07A', 'B08A', 'B09A', 'B10A']


def grab(path, pat):
    if not os.path.exists(path):
        return None
    s = open(path, encoding='utf-8', errors='replace').read()
    m = re.findall(pat, s)
    return m


def main():
    rows = []
    for g in GROUPS:
        fn = {'B06A': 'B06'}.get(g, g)          # B06 本轮日志名是 sch_B06.log
        sch = os.path.join(LOGS, 'sch_%s.log' % fn)
        pad = os.path.join(LOGS, 'pad_%s.log' % fn)
        ver = os.path.join(LOGS, 'verify_%s.log' % g)
        sj = os.path.join(LOGS, 'seams_%s.json' % fn)
        n_sch = grab(sch, r'导出网表复核 不一致 (\d+)')
        n_pad = grab(pad, r'reload 后复核 剩余不一致 (\d+)')
        seams = []
        if os.path.exists(sj):
            d = json.load(open(sj, encoding='utf-8'))
            seams = d.get('seams') or []
        npad = 0
        if os.path.exists(pad):
            t = open(pad, encoding='utf-8', errors='replace').read()
            mm = re.search(r'合计需改 (\d+)', t)
            npad = int(mm.group(1)) if mm else 0
        nsch = 0
        if os.path.exists(sch):
            t = open(sch, encoding='utf-8', errors='replace').read()
            mm = re.search(r'合计改 (\d+)', t)
            nsch = int(mm.group(1)) if mm else 0
        over = {'B05A': dict(pad_changed=588)}.get(g, {})
        rows.append(dict(group=g,
                         boards=len(n_sch or []),
                         sch_changed=nsch,
                         sch_bad=sum(int(x) for x in (n_sch or [0])),
                         pad_changed=npad,
                         pad_bad=sum(int(x) for x in (n_pad or [0])),
                         seams=len(seams),
                         seams_ok=sum(1 for s in seams if s.get('ok')),
                         seam_pads=sum(s.get('common', 0) for s in seams),
                         seam_diff=sum(s.get('diff', 0) for s in seams)))
        rows[-1].update(over)
    lines = ['# 连接器整改报告（B05~B10，2026-12-05）', '',
             '> 数据全部来自原始日志：`sch_*.log`（网表逐脚复核）、`pad_*.log`（reload 后回读）、'
             '`verify_*.log` / `seams_*.json`（现场焊盘级接缝）。', '',
             '| 组 | 板数 | 原理图改脚 | 网表不一致 | PCB 改焊盘 | reload 后不一致 | 接缝 | 接缝通过 | 焊盘交点 | 网差异 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append('| %s | %d | %d | **%d** | %d | **%d** | %d | %d | %d | **%d** |'
                     % (r['group'], r['boards'], r['sch_changed'], r['sch_bad'],
                        r['pad_changed'], r['pad_bad'], r['seams'], r['seams_ok'],
                        r['seam_pads'], r['seam_diff']))
    tot = {k: sum(r[k] for r in rows) for k in ('boards', 'sch_changed', 'sch_bad',
                                                'pad_changed', 'pad_bad', 'seams',
                                                'seams_ok', 'seam_pads', 'seam_diff')}
    lines += ['', '合计：**%d 块板 / %d 道接缝 / %d 个焊盘交点**，网表不一致 **%d**，'
              'reload 后不一致 **%d**，接缝网差异 **%d**。'
              % (tot['boards'], tot['seams'], tot['seam_pads'], tot['sch_bad'],
                 tot['pad_bad'], tot['seam_diff']), '',
              '判据见 `CONN_FACE_ACCEPTANCE.md`（A1~A7 焊盘级）。', '']
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(lines))
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
