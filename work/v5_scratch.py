# -*- coding: utf-8 -*-
"""第五轮：整板从零重布 + **收紧模型到真实规则下限** + 更细栅格。

## 为什么不再做「只重布失败网」

v3（seed = 现有计划，只重布失败网，rip-max 48，3600s）实测 25 块里只有 1 块
有提升（B10A_b3 8→4），其余**一个网都没减少**。说明这些残网不是「预算不够」，
而是**周围已经布好的铜把它围死**——只动失败网时，路由器能 rip 的邻居有限。

整板从零重布时所有铜都是它自己布的，通道按全局最优分配，这是 K94 实测
（B08A_b4 28→0、B06A_b4 31→0）有效的路径。

## 判据

产物先离线 verify_plan 复算，只有 `errors==0 且 failed < 现有` 才允许安装。
安装由 `work/install_v4.py` 做（不动这里）。

usage: v5_scratch.py [--workers 3] [--time 10800] [board ...]
"""
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
R = ROOT + '/.work_b04r_route_20261202/scripts/router_neg18.py'
V = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
DUMP = ROOT + '/.work_route_20261205/dumps'
OUT = ROOT + '/.work_route_20261205/out'
OUTD = ROOT + '/.work_route_20261205/v5_local'
RES = OUTD + '/results.json'
LOCK = threading.Lock()
os.makedirs(OUTD, exist_ok=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def save_res(d):
    with LOCK:
        cur = {}
        if os.path.exists(RES):
            try:
                cur = json.load(open(RES, encoding='utf-8'))
            except Exception:
                cur = {}
        cur.update(d)
        tmp = RES + '.tmp'
        json.dump(cur, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.replace(tmp, RES)


def cur_failed(b):
    p = os.path.join(OUT, b, 'plan_final.json')
    if not os.path.exists(p):
        return None
    try:
        return sum(1 for e in jl(p) if e.get('failed'))
    except Exception:
        return None


def work(b, cap):
    out = os.path.join(OUTD, b + '.json')
    if os.path.exists(out) and os.path.getsize(out) > 1000:
        pass
    else:
        cmd = [sys.executable, R, '--model', os.path.join(DUMP, b + '.json'),
               '--out', out, '--report', os.path.join(OUTD, b + '.rep.json'),
               '--iters', '4', '--time', str(cap), '--rip-max', '32']
        # 收紧到真实规则下限（见 AGENTS.md K88 / K63）：
        #   PAD_INFLATE ≥ 3+5.98=8.98 → 9；TRACK_INFLATE ≥ 3+3+4.02=10.02 → 10.1
        #   VIA_TRK_INFLATE ≥ 12.01+3+5.98=20.99 → 21；VIA_PAD ≥ 17.99 → 18
        # 栅格 4 → 3 mil：通道分辨率 +33%，慢一些但难板值得
        env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
                   ROUTE_ORDER='short', ROUTE_VIA_PAD_INFLATE='18',
                   ROUTE_PAD_INFLATE='9', ROUTE_TRACK_INFLATE='10.1',
                   ROUTE_VIA_TRK_INFLATE='21', ROUTE_STEP='3')
        t0 = time.time()
        try:
            subprocess.run(cmd, capture_output=True, env=env, timeout=cap * 2 + 900)
        except subprocess.TimeoutExpired:
            print('%-20s 超时无产物' % b, flush=True)
        print('%-20s 路由 %ds' % (b, time.time() - t0), flush=True)
    if not os.path.exists(out):
        save_res({b: {'failed': None, 'errors': None, 'note': 'no artifact'}})
        return
    try:
        pl = jl(out)
        nf = sum(1 for e in pl if e.get('failed'))
    except Exception as e:
        save_res({b: {'failed': None, 'errors': None, 'note': 'bad json %s' % e}})
        return
    # 离线复算
    vp = out.replace('.json', '.verify.json')
    errs = None
    try:
        subprocess.run([sys.executable, V, '--dump', os.path.join(DUMP, b + '.json'),
                        '--plan', out, '--out', vp],
                       capture_output=True, timeout=3000,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        if os.path.exists(vp):
            errs = len(jl(vp).get('errors') or [])
    except subprocess.TimeoutExpired:
        pass
    old = cur_failed(b)
    save_res({b: {'failed': nf, 'errors': errs, 'old': old,
                  'gain': (old - nf) if (old is not None) else None}})
    print('%-20s failed=%s errors=%s (现有 %s)' % (b, nf, errs, old), flush=True)


def main():
    a = sys.argv[1:]
    cap = int(a[a.index('--time') + 1]) if '--time' in a else 10800
    nw = int(a[a.index('--workers') + 1]) if '--workers' in a else 3
    only = [x for x in a if not x.startswith('--') and not x.isdigit()]
    boards = []
    for d in sorted(os.listdir(OUT)):
        if not os.path.exists(os.path.join(OUT, d, 'route_summary.json')):
            continue
        if not os.path.exists(os.path.join(DUMP, d + '.json')):
            continue
        n = cur_failed(d)
        if n is None or n == 0:
            continue
        boards.append(d)
    if only:
        boards = [b for b in boards if b in only]
    print('待整板重布 %d 块：%s' % (len(boards), ', '.join(boards)), flush=True)
    with ThreadPoolExecutor(max_workers=nw) as ex:
        list(ex.map(lambda b: work(b, cap), boards))
    print('V4_DONE', flush=True)


if __name__ == '__main__':
    main()
