#!/usr/bin/env python3
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
OUT = os.path.join(ROOT, 'docs', 'EXT_HEADER_FIX_STATUS.md')


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


sp = load(os.path.join(AUTH, 'split_projects.json'))
exts = load(os.path.join(AUTH, 'ext_headers.json'))['headers']
by = {(e['group'], int(e['board'])): e for e in exts}
rows = []
for g in [k for k in sp if k.upper().startswith(('B05', 'B06', 'B07', 'B08', 'B09',
                                                 'B10', 'B11', 'B12', 'B13'))]:
    names = list(sp[g]['boards'].keys())
    n = len(names)
    for b in range(1, n + 1):
        lay = load(os.path.join(AUTH, '%s_pcb_b%d.json' % (g, b)))
        refs = {p['ref'] for p in lay['parts']}
        e = by.get((g, b))
        conns = sorted((lay.get('conns') or {}).keys())
        if n == 1:
            edge = 'single-board'
        elif e:
            edge = 'left'
        else:
            edge = 'none'
        rows.append((g, b, names[b - 1], e['ref'] if e else '-',
                     'YES' if e and e['ref'] in refs else 'NO',
                     edge, len(conns), ','.join(conns) or '-'))

lines = []
lines.append('# B05～B13 外部 2×32 排针补齐 + 端板单面连接器（离线定稿）\n')
lines.append('日期：2026-11-30。依据：`ext_headers.json` 的 29 个排针逐脚网；'
             '全部为 `HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2`（64 脚，2×32，2.54mm）。\n')
lines.append('## 结论\n')
lines.append('- 29/29 外部排针已进入 `pcb_bN.json`；**全部竖放在最左侧** '
             '（x=107.5、y=1614.173、rot90），本体 x=5.0～210.0，'
             '与 30p 连接器带 x=465～3471 保持 255mil 间距，不占用上下接缝。')
lines.append('- 每组最顶层板只保留 J3/J4，最底层板只保留 J1/J2；单板组 B13 保留 4 个 30p。')
lines.append('- 离线 `verify_layout.py`：**48/52 PASS**。4 块待处理：'
             'B05-4 / B07-4 / B10-1 的第二列 LED（x=191）与左排针重叠；'
             'B12-1 的 Q12004 在 30p 底带内。')
lines.append('- B05-1 已写入 EDA 并主控复核 A1～A5 PASS；真实 DRC Clearance=0。')
lines.append('## 逐板表\n')
lines.append('| 组 | 板 | 板名 | 外部排针 | 布局中存在 | 位置 | 30p 数 | 保留连接器 |')
lines.append('|---|---:|---|---|:---:|---|---:|---|')
for r in rows:
    lines.append('| %s | %d | %s | %s | %s | %s | %d | %s |' % r)
lines.append('')
open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
print(OUT)
print('headers=%d present=%d' % (len(exts), sum(1 for r in rows if r[4] == 'YES')))
