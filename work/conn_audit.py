#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连接器结构审计（只读 EDA 现场）：每块板的 J1~J4 层 + 焊盘质心 + 覆盖范围。

判据（CONN_FACE_ACCEPTANCE A1）：
  首板：两个都在 L2（一个靠胶装 y≈235.35、一个靠外侧 y≈3052.76）
  中间板：L1 两个 + L2 两个
  末板：两个都在 L1（一个 y≈2993.0、一个 y≈175.58）

usage: conn_audit.py B06A_CONV2 [--boards 1,2]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import groups as G


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--boards', default='')
    a = ap.parse_args()
    proj = G.proj_of(a.group)
    ds = G.docs(a.group)
    want = None
    if a.boards:
        want = [int(x) for x in a.boards.split(',')]
    G.log('== %s  proj=%s' % (a.group, proj))
    G.ensure_project(proj)
    res = {}
    for no in sorted(ds):
        if want and no not in want:
            continue
        d = ds[no]
        rc, txt = G.call(proj, ['pcb', 'list', '--include-pads', '--doc', d['pcb']], 1800)
        j = G.jl(txt) or {}
        cs = (j.get('result') or j or {}).get('components') or []
        row = {}
        for c in cs:
            de = str(c.get('designator') or '').upper()
            if de not in ('J1', 'J2', 'J3', 'J4'):
                continue
            pads = c.get('pads') or []
            xs = [p['x'] for p in pads if p.get('x') is not None]
            ys = [p['y'] for p in pads if p.get('y') is not None]
            cx = round(sum(xs) / len(xs), 2) if xs else None
            cy = round(sum(ys) / len(ys), 2) if ys else None
            row[de] = {'layer': c.get('layer'), 'npad': len(pads),
                       'cx': cx, 'cy': cy,
                       'x0': min(xs) if xs else None, 'x1': max(xs) if xs else None,
                       'y0': min(ys) if ys else None, 'y1': max(ys) if ys else None,
                       'pads': [{'padNumber': p.get('padNumber'), 'x': p.get('x'),
                                 'y': p.get('y')} for p in pads]}
        res[str(no)] = row
        G.log('板%-2d %s' % (no, d['name']))
        for de in ('J1', 'J2', 'J3', 'J4'):
            if de in row:
                r = row[de]
                G.log('   %s L%d 焊盘%2d 质心(%8.2f,%8.2f) y[%7.1f..%7.1f]'
                      % (de, r['layer'], r['npad'], r['cx'], r['cy'], r['y0'], r['y1']))
    out = 'work/%s_conn_live.json' % a.group
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    G.log('已写 %s' % out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
