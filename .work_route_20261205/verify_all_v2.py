# -*- coding: utf-8 -*-
"""批量离线复算 v2 计划（verify_plan），结果写独立文件 verify_verdicts.json。

不写 results.json —— 那个文件正被 v2_repair 主进程反复覆盖（并发竞态）。
install_v2 会同时读两个来源。
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
V = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
V2 = ROOT + '/.work_route_20261205/v2_local'
DUMP = ROOT + '/.work_route_20261205/dumps'
OUT = V2 + '/verify_verdicts.json'
TMP = os.path.join(os.environ.get('TEMP', '/tmp'), 'vv')
os.makedirs(TMP, exist_ok=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def work(b):
    if os.path.exists(OUT):
        try:
            cur = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            cur = {}
        if b in cur:
            return
    else:
        cur = {}
    rp = os.path.join(TMP, b + '.json')
    if os.path.exists(rp):
        os.remove(rp)
    t0 = time.time()
    try:
        subprocess.run([sys.executable, V, '--dump', os.path.join(DUMP, b + '.json'),
                        '--plan', os.path.join(V2, b + '.json'), '--out', rp],
                       capture_output=True, timeout=2400,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    except subprocess.TimeoutExpired:
        return
    n = None
    if os.path.exists(rp):
        try:
            n = len(jl(rp).get('errors') or [])
        except Exception:
            n = None
    try:
        cur = json.load(open(OUT, encoding='utf-8'))
    except Exception:
        cur = {}
    cur[b] = {'errors': n, 'sec': int(time.time() - t0)}
    json.dump(cur, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%-22s errors=%-5s %4ds' % (b, n, time.time() - t0), flush=True)


def main():
    bs = [f[:-5] for f in sorted(os.listdir(V2))
          if f.endswith('.json') and not f.endswith('.rep.json')
          and f not in ('results.json', 'verify_verdicts.json')]
    print('待复算 %d 块' % len(bs), flush=True)
    with ThreadPoolExecutor(max_workers=5) as ex:
        list(ex.map(work, bs))
    print('VERIFY_DONE', flush=True)


if __name__ == '__main__':
    main()
