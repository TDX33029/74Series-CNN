# -*- coding: utf-8 -*-
"""批量跑 seam_first（长网优先两阶段），多进程并行。

usage: seam_all.py [--workers 3] [--time1 900] [--time2 3600] [board ...]
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = ROOT + '/.work_route_20261205/out'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    a = sys.argv[1:]
    nw = int(a[a.index('--workers') + 1]) if '--workers' in a else 3
    t1 = a[a.index('--time1') + 1] if '--time1' in a else '900'
    t2 = a[a.index('--time2') + 1] if '--time2' in a else '3600'
    only = [x for x in a if not x.startswith('--') and not x.isdigit()]
    boards = []
    for b in sorted(os.listdir(OUT)):
        p = os.path.join(OUT, b, 'plan_final.json')
        if not os.path.exists(p):
            continue
        try:
            nf = sum(1 for e in jl(p) if e.get('failed'))
        except Exception:
            continue
        if nf == 0:
            continue
        if only and b not in only:
            continue
        done = os.path.join(ROOT, '.work_route_20261205/v7_local', b + '.json')
        if os.path.exists(done) and os.path.getsize(done) > 1000:
            continue
        boards.append(b)
    print('待跑 %d 块：%s' % (len(boards), ', '.join(boards)), flush=True)

    def work(b):
        t0 = time.time()
        log = os.path.join(ROOT, '.work_route_20261205/seam_logs')
        os.makedirs(log, exist_ok=True)
        with open(os.path.join(log, b + '.log'), 'w', encoding='utf-8') as fh:
            subprocess.run([sys.executable, os.path.join(ROOT, 'work/seam_first.py'), b,
                            '--time1', t1, '--time2', t2],
                           stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT,
                           env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        print('%-20s %.0fs' % (b, time.time() - t0), flush=True)

    with ThreadPoolExecutor(max_workers=nw) as ex:
        list(ex.map(work, boards))
    print('SEAM_ALL_DONE', flush=True)


if __name__ == '__main__':
    main()
