#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汇总本轮（B05~B10 46 板）布线 / 写板 / DRC 现状 → docs/STATUS_20261205.md

数据只取原始文件：
  out/<板>/route_summary.json        布线的 errors/failed（V1）
  out_v2/<板>/route_summary.json     重布（VIA_PAD_INFLATE=13）的结果
  out/<板>/apply_apply_summary.json  写板结果 + 真实 pcb drc 计数 + 未连接网
不采信任何脚本自报的 PASS，全部重新按判据算。
"""
import glob
import json
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
OUT2 = os.path.join(ROOT, '.work_route_20261205/out_v2')
DOC = os.path.join(ROOT, 'tools/split_rebuild_20261126/docs/STATUS_20261205.md')
POWER = {'GND', '+5V', '+VLED'}


def j(p):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def main():
    boards = sorted({os.path.basename(os.path.dirname(p))
                     for p in glob.glob(os.path.join(OUT1, '*', 'route_summary.json'))}
                    | {os.path.basename(os.path.dirname(p))
                       for p in glob.glob(os.path.join(OUT2, '*', 'route_summary.json'))})
    rows = []
    tot_n = tot_f = tot_r = 0
    for b in boards:
        if '.bad_sliver' in b:
            continue
        v1 = j(os.path.join(OUT1, b, 'route_summary.json'))
        v2 = j(os.path.join(OUT2, b, 'route_summary.json'))
        ap = j(os.path.join(OUT1, b, 'apply_apply_summary.json'))
        drc = ap.get('drc') or {}
        nets = ap.get('drc_nets') or {}
        sig = sorted(n for n in nets if n and n not in POWER)
        clear = drc.get('Clearance Error', 0) if isinstance(drc, dict) else None
        written = bool(ap.get('tracks'))
        ok = written and clear == 0 and not sig
        n = (v1.get('nets') or 0) + (v1.get('failed') or 0)
        tot_n += n
        tot_f += v1.get('failed') or 0
        tot_r += v1.get('nets') or 0
        rows.append(dict(b=b, n=n, n1=v1.get('nets'), f1=v1.get('failed'),
                         e1=v1.get('errors'), n2=v2.get('nets'), f2=v2.get('failed'),
                         e2=v2.get('errors'), tracks=ap.get('tracks'),
                         clear=clear, conn=drc.get('Connection Error'),
                         nl=drc.get('Netlist Error'), sig=sig, ok=ok))
    wr = [r for r in rows if r['tracks']]
    good = [r for r in wr if r['clear'] == 0 and not r['sig']]
    lines = ['# B05~B10 布线 / 写板 / DRC 现状（2026-12-05）', '',
             '> 数据全部来自原始文件（`route_summary.json` / `apply_apply_summary.json`），'
             '判据在 `AGENTS.md` K54/K58/K81。', '',
             '- 板数 **%d**，网数 **%d**，V1 已布 **%d**（%.1f%%），失败 **%d**'
             % (len(rows), tot_n, tot_r, 100.0 * tot_r / max(tot_n, 1), tot_f),
             '- 已写入 EDA：**%d** 块（Clearance=0 且无未连信号网：**%d** 块）'
             % (len(wr), len(good)), '',
             '| 板 | 网 | V1 布通 | V1 失败 | V1 间距错 | V2 布通 | V2 失败 | 写入 tracks | Clearance | Connection | 未连信号网 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        lines.append('| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            r['b'], r['n'], r['n1'], r['f1'], r['e1'], r['n2'], r['f2'],
            r['tracks'] or '-', '**0**' if r['clear'] == 0 else (r['clear'] if r['clear'] is not None else '-'),
            r['conn'] if r['conn'] is not None else '-',
            ('%d: %s' % (len(r['sig']), ', '.join(x.split('/')[-1] for x in r['sig'][:3])))
            if r['sig'] else '0'))
    tot2 = sum((r['f2'] or 0) for r in rows if r['f2'] is not None)
    if any(r['f2'] is not None for r in rows):
        lines += ['', 'V2（含已完成的 %d 块）失败合计 **%d**。' % (
            sum(1 for r in rows if r['f2'] is not None), tot2)]
    os.makedirs(os.path.dirname(DOC), exist_ok=True)
    open(DOC, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines[:8]))
    print('... 写入', DOC, '共', len(rows), '行')


if __name__ == '__main__':
    main()
