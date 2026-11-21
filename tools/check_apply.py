#!/usr/bin/env python3
"""比对 EDA 实际 dump 与 plan.json 的摆放偏差。

用法: python tools/check_apply.py <dump.json> <plan.json> [容差mil=0.6]
dump 格式: tools/eda_dump_positions.py 的输出 [{des,x,y,rot,layer}, ...]
退出码: 0=全部匹配, 1=有偏差。
"""
import json
import sys


def main():
    dump = {c['des']: c for c in json.load(open(sys.argv[1], encoding='utf-8'))}
    plan = {p['des']: p for p in json.load(open(sys.argv[2], encoding='utf-8'))['placements']}
    tol = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6
    bad, missing = [], []
    for des, p in plan.items():
        if des not in dump:
            missing.append(des)
            continue
        c = dump[des]
        dx, dy = c['x'] - p['x'], c['y'] - p['y']
        dr = abs((round(c['rot']) - round(p['rot'])) % 360)
        dr = min(dr, 360 - dr)
        dl = (c['layer'] == 1) != (p.get('layer', 1) == 1)
        if abs(dx) > tol or abs(dy) > tol or dr > 1 or dl:
            bad.append((des, f'dx={dx:.2f} dy={dy:.2f} rot={c["rot"]}/{p["rot"]} layer={c["layer"]}/{p.get("layer",1)}'))
    print(f'比对 {len(plan)} 项 (dump {len(dump)}): 偏差 {len(bad)}, 缺失 {len(missing)}')
    for b in bad[:20]:
        print('  ', b[0], b[1])
    if missing:
        print('  缺失:', missing[:20])
    if bad or missing:
        sys.exit(1)
    print('结果: 摆放与 plan.json 完全一致')


if __name__ == '__main__':
    main()
