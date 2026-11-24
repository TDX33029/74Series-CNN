#!/usr/bin/env python3
"""分析单板几何结构：板框、芯片列、LED 列、Q/R 背面分布、芯片间隙。

用法: python -I tools/overlap_scan/inspect_board.py PCB28 [PCB107 PCB88]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')


def load(name):
    return json.load(open(os.path.join(DATA, f'{name}_dump.json'), encoding='utf-8'))


def clusters(vals, tol=3.0):
    vals = sorted(vals)
    out = []
    for v in vals:
        if out and abs(v - out[-1][-1]) <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def main():
    rep = json.load(open(os.path.join(HERE, 'report_all.json'), encoding='utf-8'))
    by = {b['name']: b for b in rep['boards']}
    for name in sys.argv[1:]:
        d = load(name)
        b = by[name]
        chips = b['chipBoxes']
        comps = d['components']
        outline = d.get('outline')
        print(f'\n================ {name} ================')
        print('outline:', json.dumps(outline, ensure_ascii=False)[:300])
        led = [c for c in comps if str(c['designator']).startswith('LED')]
        q = [c for c in comps if str(c['designator']).startswith('Q')]
        r = [c for c in comps if str(c['designator']).startswith('R')]
        j = [c for c in comps if str(c['designator']).startswith('J')]
        print(f'chips={len(chips)} LED={len(led)} Q={len(q)} R={len(r)} J={len(j)} '
              f'total={len(comps)}')
        print('  layers: chips', sorted({c["layer"] for c in chips}),
              'LED', sorted({c["layer"] for c in led}),
              'Q', sorted({c["layer"] for c in q}),
              'R', sorted({c["layer"] for c in r}))
        # 芯片列
        xs = [c['x'] for c in chips]
        cols = clusters(xs, tol=60)
        print(f'chip x clusters (tol60): {[round(sum(c)/len(c),1) for c in cols]}')
        for ci, cl in enumerate(cols):
            cx = sum(cl) / len(cl)
            members = sorted([c for c in chips if c['x'] in cl], key=lambda c: c['y'])
            print(f'  COL{ci} x~{cx:.1f} n={len(members)}')
            prev = None
            for c in members:
                gap = '' if prev is None else f' gap_up={round(c["minY"] - prev["maxY"], 1)}'
                print(f'    {c["des"]:8s} y={c["y"]:9.1f} rot={c.get("rot")} '
                      f'body={c["w"]}x{c["h"]} area={c.get("area")} '
                      f'y[{c["minY"]:.1f},{c["maxY"]:.1f}]{gap}')
                prev = c
        print('  LED (fixed):')
        for c in sorted(led, key=lambda c: c['y']):
            print(f'    {c["designator"]:22s} x={c["x"]:8.1f} y={c["y"]:9.1f} '
                  f'layer={c["layer"]}')
        print('  J (fixed):')
        for c in sorted(j, key=lambda c: c['y']):
            print(f'    {c["designator"]:12s} x={c["x"]:9.1f} y={c["y"]:9.1f} '
                  f'layer={c["layer"]}')


if __name__ == '__main__':
    main()
