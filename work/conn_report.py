#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05 连接器现状报告（只读现场）：结构 + 每个连接器 60 脚 + 接缝对位。

usage: conn_report.py [--out .work_b05_fix_20261205/CONN_REPORT.md]
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, 'work')
from eda_exec import _win      # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PRJ = '2a6c04d9a5634c1a9af943051daac1b3'
DOC = {'1': '65990a1f5e3909e3', '2': '9482b1341e5d5a16',
       '3': '0913299119161902', '4': '52c5ea1d2944005e'}
H = 3228.3465
POWER = {'GND', '+5V', '+VLED'}


def jl(txt):
    i = txt.find('{')
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def call(args, t=900):
    w = _win()
    r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', env=ENV, timeout=t)
    return r.returncode, ((r.stdout or '') + (r.stderr or ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='.work_b05_fix_20261205/CONN_REPORT.md')
    a = ap.parse_args()
    boards = {}
    L = []
    L.append('# B05 连接器现状（现场读数）\n')
    L.append('生成时间 %s\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
    for b in sorted(DOC):
        call(['doc', 'switch', DOC[b], '--project', PRJ])
        call(['doc', 'reload', '--project', PRJ, '--doc', DOC[b]])
        rc, txt = call(['pcb', 'list', '--include-pads', '--project', PRJ, '--doc', DOC[b]])
        d = jl(txt) or {}
        cs = (d.get('result') or {}).get('components') or []
        info = {}
        for c in cs:
            de = str(c.get('designator') or '').upper()
            if de not in ('J1', 'J2', 'J3', 'J4'):
                continue
            pads = c.get('pads') or []
            ys = [p['y'] for p in pads]
            info[de] = dict(layer=c.get('layer'), pads=pads,
                            end='靠胶装端' if (min(ys) + max(ys)) / 2 < H / 2 else '靠外侧端')
        boards[b] = info
        L.append('\n## 板%s\n' % b)
        L.append('| 连接器 | 层 | 端 | 焊盘数 | 电源脚 | 信号网 | 空脚 |')
        L.append('|---|---|---|---:|---:|---:|---:|')
        for de in sorted(info):
            pads = info[de]['pads']
            sig = [p for p in pads if (p.get('net') or '') not in POWER]
            used = [p for p in sig if p.get('net')]
            L.append('| %s | L%d | %s | %d | %d | %d | %d |'
                     % (de, info[de]['layer'], info[de]['end'], len(pads),
                        len(pads) - len(sig), len(used), len(sig) - len(used)))
    # 接缝
    L.append('\n## 接缝对位（第2面 vs 第3面）\n')
    L.append('| 接缝 | 同坐标焊盘 | 网名不同 | 功能网 | 结果 |')
    L.append('|---|---:|---:|---:|---|')
    ok = True
    for x, y in (('1', '2'), ('2', '3'), ('3', '4')):
        A = {(round(p['x'], 2), round(p['y'], 2)): (p.get('net') or '')
             for c in boards[x].values() if c['layer'] == 2 for p in c['pads']}
        B = {(round(p['x'], 2), round(p['y'], 2)): (p.get('net') or '')
             for c in boards[y].values() if c['layer'] == 1 for p in c['pads']}
        com = set(A) & set(B)
        diff = [p for p in com if A[p] != B[p]]
        fn = {v for v in A.values() if v and v not in POWER}
        good = not diff and set(A) == set(B)
        ok &= good
        L.append('| %s→%s | %d | %d | %d | %s |'
                 % (x, y, len(com), len(diff), len(fn), 'PASS' if good else 'FAIL'))
    L.append('\n**总结论：%s**\n' % ('全部接缝焊盘级一致' if ok else '存在不一致'))
    # 逐脚表
    tgt = json.load(open('work/B05_conn_target.json', encoding='utf-8'))
    L.append('\n## 目标网表（逐脚，供核对）\n')
    for b in sorted(tgt):
        L.append('\n### 板%s\n' % b)
        for face in ('f1', 'f2'):
            for de in sorted(tgt[b].get(face) or {}):
                m = tgt[b][face][de]
                L.append('\n**%s（%s）**\n' % (de, '正面 L1' if face == 'f1' else '反面 L2'))
                L.append('| 脚 | 网 |')
                L.append('|---:|---|')
                for p in range(1, 61):
                    L.append('| %d | %s |' % (p, m.get(str(p)) or '—'))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L[:14]))
    print('...')
    print('写出 %s' % a.out)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
