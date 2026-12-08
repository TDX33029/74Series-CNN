#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源收尾批处理：按 DRC 未连数从少到多跑 power_finish，逐板落盘结果。

usage:
  python work/power_batch2.py [--n 10] [--rounds 2] [--skip B05A_POOL1_b1,B05A_POOL1_b2]
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
OUT = os.path.join(ROOT, '.work_route_20261205/finish')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def sweep_boards():
    d = json.load(open(os.path.join(ROOT, '.work_route_20261205/drc_sweep.json'),
                       encoding='utf-8'))
    rows = []
    for b, v in d.items():
        c = (v or {}).get('counts') or {}
        rows.append((int(c.get('Connection Error') or 0), b))
    rows.sort()
    return [b for _n, b in rows]


def main():
    a = sys.argv[1:]
    n = int(a[a.index('--n') + 1]) if '--n' in a else 10
    rounds = int(a[a.index('--rounds') + 1]) if '--rounds' in a else 2
    skip = set()
    if '--skip' in a:
        skip = set(a[a.index('--skip') + 1].split(','))
    done = set()
    p = os.path.join(OUT, 'progress.json')
    if os.path.exists(p):
        done = set(json.load(open(p, encoding='utf-8')).get('done') or [])
    boards = [b for b in sweep_boards() if b not in skip and b not in done][:n]
    log('本批 %d 块: %s' % (len(boards), boards))
    import power_finish as PF
    recs = []
    for b in boards:
        t0 = time.time()
        try:
            r = PF.one(b, False, rounds)
        except Exception as e:
            log('%s FAIL %s' % (b, str(e)[:200]))
            r = {'board': b, 'error': str(e)[:200]}
        r['sec'] = round(time.time() - t0, 0)
        recs.append(r)
        done.add(b)
        json.dump({'done': sorted(done), 'updated': time.strftime('%Y-%m-%d %H:%M:%S')},
                  open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log('%s 用时 %ss -> %s' % (b, r['sec'],
                                  json.dumps(r.get('final') or r.get('rounds'), ensure_ascii=False)[:160]))
        json.dump(recs, open(os.path.join(OUT, 'batch_%s.json' % time.strftime('%H%M%S')),
                             'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('本批完成')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
