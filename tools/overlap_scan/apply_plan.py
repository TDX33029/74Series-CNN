#!/usr/bin/env python3
"""把离线排布计划应用到 EasyEDA 板（逐器件 pcb move），然后保存/重载/回读。

用法: python -I tools/overlap_scan/apply_plan.py <BOARD> <DOC_UUID> [--dry]
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = '74CNN-BRD'


def run(args, timeout=600):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=timeout)
    out = r.stdout or ''
    try:
        d, _ = json.JSONDecoder().raw_decode(out)
        return d
    except Exception:
        return {'ok': False, 'raw': out[-500:], 'stderr': (r.stderr or '')[-300:]}


def main():
    board, doc = sys.argv[1], sys.argv[2]
    dry = '--dry' in sys.argv
    plan = json.load(open(os.path.join(HERE, f'plan3_{board}.json'), encoding='utf-8'))
    dump = run(['pcb', 'dump', '--doc', doc, '--project', PROJ,
                '--no-silk', '--no-rules', '--no-layers'])
    comps = {c['designator']: c for c in dump['components']}
    print(f'[{board}] routedLines={dump.get("routedLines")} components={len(comps)}')

    jobs = []
    for k, v in plan['chips'].items():
        if abs(v['dx']) < 0.005 and abs(v['dy']) < 0.005:
            continue
        jobs.append((k, comps[k]['primitiveId'], v['dx'], v['dy']))
    pa = plan.get('passives') or {}
    if pa:
        dx = next(iter(pa.values()))['dx']
        ids = [comps[k]['primitiveId'] for k in pa]
        jobs.append((f'R/Q x{len(ids)}', ','.join(ids), dx, 0.0))

    print(f'[{board}] 待移动 {len(jobs)} 批')
    for name, ids, dx, dy in jobs:
        if dry:
            print(f'  DRY {name:12} dx={dx:+9.3f} dy={dy:+9.3f}')
            continue
        d = run(['pcb', 'move', '--doc', doc, '--project', PROJ,
                 '--ids', ids, '--dx', f'{dx:.3f}', '--dy', f'{dy:.3f}'])
        if not d.get('ok'):
            print(f'  FAIL {name}: {json.dumps(d, ensure_ascii=False)[:300]}')
            return 1
        mv = d['result'].get('moved') or []
        print(f'  ok {name:12} dx={dx:+9.3f} dy={dy:+9.3f} n={len(mv)}')

    if dry:
        return 0
    d = run(['pcb', 'save', '--doc', doc, '--project', PROJ])
    print('  save:', d.get('result'))
    r = subprocess.run(['easyeda', 'doc', 'reload', '--doc', doc, '--project', PROJ],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=300)
    print('  reload:', (r.stdout or '').strip()[:120])

    # 回读校验
    dump2 = run(['pcb', 'dump', '--doc', doc, '--project', PROJ,
                 '--no-silk', '--no-rules', '--no-layers'])
    c2 = {c['designator']: c for c in dump2['components']}
    worst = 0.0
    bad = []
    for k, v in plan['chips'].items():
        got = (c2[k]['x'], c2[k]['y'])
        err = math.hypot(got[0] - v['x'], got[1] - v['y'])
        worst = max(worst, err)
        if err > 0.02:
            bad.append((k, got, (v['x'], v['y']), round(err, 3)))
    print(f'  回读: 最大偏差 {worst:.4f}mil, 超差 {len(bad)} 片')
    for b in bad[:5]:
        print('    ', b)
    if pa:
        pk = next(iter(pa))
        want = comps[pk]['x'] + pa[pk]['dx']
        print(f'  R/Q 回读: {pk} x={c2[pk]["x"]:.3f} want={want:.3f} '
              f'diff={c2[pk]["x"]-want:+.3f}')
    return 0 if not bad else 2


if __name__ == '__main__':
    sys.exit(main())
