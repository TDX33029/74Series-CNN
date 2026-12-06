# -*- coding: utf-8 -*-
"""生成写板顺序：failed=0 的板优先，其余按 failed 升序。

用法：
  write_order.py                -> 打印两批 --only 参数
  write_order.py --json out.txt -> 写 JSON

排除项（用户 2026-12-06 明确要求）：B09A_FC2_b4 / B09A_FC2_b5 暂不写入。
"""
import glob
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = ROOT + '/.work_route_20261205/out'
SKIP = {'B09A_FC2_b4', 'B09A_FC2_b5'}


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    rows = []
    for p in sorted(glob.glob(OUT + '/*/plan_final.json')):
        b = os.path.basename(os.path.dirname(p))
        if b in SKIP:
            continue
        try:
            f = sum(1 for e in jl(p) if e.get('failed'))
        except Exception:
            f = 10 ** 6
        done = os.path.exists(os.path.join(os.path.dirname(p), 'apply_apply_summary.json'))
        rows.append((f, b, done))
    todo = [r for r in rows if not r[2]]
    tier0 = [b for f, b, d in todo if f == 0]
    rest = [b for f, b, d in sorted(todo) if f > 0]
    print('已写过 %d 块，待写 %d 块（排除 %s）' % (len(rows) - len(todo), len(todo),
                                              ','.join(sorted(SKIP))))
    print('一批 failed=0：%d 块' % len(tier0))
    print(','.join(tier0) or '(空)')
    print('二批 其余：%d 块' % len(rest))
    print(','.join(rest) or '(空)')
    if '--json' in sys.argv:
        i = sys.argv.index('--json')
        tgt = sys.argv[i + 1] if len(sys.argv) > i + 1 else OUT + '/../write_order.json'
        json.dump({'tier0': tier0, 'rest': rest, 'skip': sorted(SKIP)},
                  open(tgt, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('已写 %s' % tgt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
