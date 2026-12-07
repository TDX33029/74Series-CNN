# -*- coding: utf-8 -*-
"""全批电源缝合队列：读 boards.txt，跳过已完成的板，分批调用 power_vias.py。

判据（report.json）：`left == 0` 才算完成；有 `clearance` 错误或 `left>0` 的板
留到下一轮（可用 `--retry-fail` 强制重跑）。

usage: power_all.py [--batch 6] [--retry-fail] [--limit N] [--max-rounds 2]
"""
import json
import os
import subprocess
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
PD = os.path.join(ROOT, '.work_route_20261205', 'power')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def main():
    a = sys.argv[1:]
    batch = int(a[a.index('--batch') + 1]) if '--batch' in a else 6
    limit = int(a[a.index('--limit') + 1]) if '--limit' in a else 10 ** 6
    rounds = a[a.index('--max-rounds') + 1] if '--max-rounds' in a else '2'
    retry = '--retry-fail' in a
    only_bad = '--only-bad' in a
    boards = [x.strip() for x in open(os.path.join(PD, 'boards.txt'), encoding='utf-8')
              if x.strip()]
    rep = {}
    rp = os.path.join(PD, 'report.json')
    if os.path.exists(rp):
        for r in json.load(open(rp, encoding='utf-8')):
            rep[r['board']] = r
    todo = []
    for b in boards:
        r = rep.get(b) or {}
        if only_bad:
            # 只重跑"从没跑过"或"报错回滚"的板；left>0 但成功的板不动
            if b in rep and not r.get('error'):
                continue
            todo.append(b)
            continue
        done = (r.get('left') == 0 and not r.get('error'))
        if done and not retry:
            continue
        todo.append(b)
    todo = todo[:limit]
    print('待缝合 %d 块（总 %d，已完成 %d）' % (len(todo), len(boards),
                                              len(boards) - len(todo)), flush=True)
    for i in range(0, len(todo), batch):
        ch = todo[i:i + batch]
        print('== 批次 %s' % ','.join(ch), flush=True)
        subprocess.run([sys.executable, os.path.join(ROOT, 'work/power_vias.py')] +
                       ch + ['--rounds', rounds], cwd=ROOT, env=ENV)
    print('POWER_ALL_DONE', flush=True)
    # 汇总
    rep = {}
    if os.path.exists(rp):
        for r in json.load(open(rp, encoding='utf-8')):
            rep[r['board']] = r
    ok = sum(1 for b in boards if (rep.get(b) or {}).get('left') == 0
             and not (rep.get(b) or {}).get('error'))
    bad = [(b, (rep.get(b) or {}).get('left'), (rep.get(b) or {}).get('error'))
           for b in boards if b not in rep or (rep.get(b) or {}).get('left') != 0]
    print('完成 %d/%d' % (ok, len(boards)))
    for b, l, e in bad:
        print('  待处理 %-18s left=%s err=%s' % (b, l, e))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
