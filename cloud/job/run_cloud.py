#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端批量布线调度器（Linux/Windows 通用，纯离线，绝不碰 EDA）。

## 设计契约

**输入**：`dumps/<board>.json`（PCB dump）
**输出**：`out/<board>/plan_final.json` + `verify.json` + `summary.json`

本地只负责「把 dump 传上去」和「把 plan 取回来写 EDA」。中间的计算全在云端，
不依赖任何 EDA 端口、不读注册表、不碰 lxeda 进程。

## 并行策略

* **板级并行**：每块板一个进程（`--workers N`，建议 = 核数 - 1）。
* **板内单线程**：路由器本身是单线程 A*，不内部并行。
* 内存：单块板峰值约 300~500 MB（masks 是 `NL×NY×NX` 的 numpy 数组），
  16 核 32 GB 可稳跑 8~10 块并发。

## 用法

```bash
# 一次跑完 dumps/ 下所有板
python3 run_cloud.py --all --workers 16 --time 7200 --rounds 3

# 只跑指定板
python3 run_cloud.py --boards B08A_FC1_b3,B06A_CONV2_b2 --workers 8

# 先看会跑什么（不实际执行）
python3 run_cloud.py --all --dry

# 断点续跑（已完成的板自动跳过）
python3 run_cloud.py --all --resume
```
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, 'lib')
# 目录可用环境变量覆盖，便于「原版 / IC上移版」两套并行跑而互不干扰
DUMPS = os.environ.get('PCBDUMPS') or os.path.join(HERE, 'dumps')
SEEDS = os.environ.get('PCBSEEDS') or os.path.join(HERE, 'seeds')
OUT = os.environ.get('PCBOUT') or os.path.join(HERE, 'out')
LOGS = os.environ.get('PCBLOGS') or os.path.join(HERE, 'logs')

ROUTER = os.path.join(LIB, 'router_neg18.py')
VERIFY = os.path.join(LIB, 'verify_plan.py')


def find_python():
    """找到「带 scipy/numpy 的」Python 解释器。

    🚨 云端实测坑（2026-12-06）：`which python3` 返回 `/usr/local/bin/python3`，
    但它是个指向 `python3.8` 的符号链接，而在 Slurm 计算节点上**解析失败**，
    真正被用到的是 `/usr/bin/python3` = **Python 3.6.8，没有 scipy**。
    所以绝不能直接用 `sys.executable`（它也可能是 3.6）。
    这里按优先级逐个探测，验证 `import numpy, scipy` 真的能过。
    """
    cands = [
        os.environ.get('PCBROUTE_PYTHON'),
        '/public/home/xc7a75t/venv/bin/python',      # HPCC 上自建 venv（一次装好，最稳）
        '/public/software/Biosoft/python3.9.6-gcc485/bin/python3',
        '/usr/local/bin/python3.8',
        '/usr/local/bin/python3',
        '/usr/bin/python3.8',
        sys.executable,
        '/usr/bin/python3',
        'python3',
    ]
    for c in cands:
        if not c:
            continue
        try:
            r = subprocess.run([c, '-c', 'import numpy, scipy; print("ok")'],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=60)
            if r.returncode == 0 and b'ok' in r.stdout:
                return c
        except Exception:
            continue
    return None

# 难网攻坚的默认参数（K57/K60/K94）
DEFAULT_ENV = dict(os.environ, ROUTE_W='2.0', ROUTE_ORDER='short')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


PY = None          # 由 find_python() 在 main() 里设定


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def run_board(board, tmax, rounds, resume, use_seed=True):
    """单块板：布线 → 复算 → 写 summary。返回结果 dict。"""
    od = os.path.join(OUT, board)
    os.makedirs(od, exist_ok=True)
    plan = os.path.join(od, 'plan_final.json')
    summ = os.path.join(od, 'summary.json')
    dump = os.path.join(DUMPS, board + '.json')

    if resume and os.path.exists(summ) and os.path.exists(plan):
        try:
            s = json.load(open(summ, encoding='utf-8'))
            if isinstance(s, dict) and s.get('errors') is not None:
                log('%-22s 已完成（failed=%s errors=%s），跳过'
                    % (board, s.get('failed'), s.get('errors')))
                return s
        except Exception:
            pass

    logf = os.path.join(LOGS, board + '.log')
    os.makedirs(LOGS, exist_ok=True)
    t0 = time.time()
    best = None
    prev = None
    # 增量修复：有 seed 计划就从它出发，只重布它标 failed 的网。
    # 比整板从零重布快数倍（多数板的失败网只有 1~30 个）。
    if use_seed:
        sp = os.path.join(SEEDS, board + '.json')
        if os.path.exists(sp):
            prev = sp
            log('%-22s 用 seed 增量修复（%s）' % (board, os.path.basename(sp)))
    # 多轮：第 1 轮空板布；后续以上一轮为 seed，只重布失败的网
    for rd in range(1, rounds + 1):
        p = os.path.join(od, 'plan_r%d.json' % rd)
        r = os.path.join(od, 'rep_r%d.json' % rd)
        cmd = [PY, ROUTER, '--model', dump, '--out', p,
               '--report', r, '--iters', '8', '--time', str(tmax)]
        if prev:
            cmd += ['--seed', prev]
            # 只重布上一轮失败的网
            failed = [e['net'] for e in jl(prev) if e.get('failed')]
            tp = os.path.join(od, 'targets_r%d.json' % rd)
            json.dump(failed, open(tp, 'w', encoding='utf-8'), ensure_ascii=False)
            # 🚨 --only 会把可 rip 的邻居也限制在 onlyset 内（router_neg18: bl &= onlyset），
            # 残网在密集铜里就恒 stuck（B01 实测 5 网 1 秒失败）。
            # 默认放开：路由只布 failed 网，但允许 rip 任意邻居，被拆的网自动进 pending 重排。
            if os.environ.get('PCBSEED_NOONLY') in ('1', 'true', 'yes'):
                cmd += ['--rip-max', '24']
            else:
                cmd += ['--only', tp, '--rip-max', '24']
        else:
            cmd += ['--rip-max', '16']
        with open(logf, 'a', encoding='utf-8') as fh:
            fh.write('\n===== round %d =====\n' % rd)
            fh.flush()
            # 硬超时兜底：路由器自己有 --time，但若卡在非计时路径（scipy 线程死锁等），
            # 必须有外层 timeout，否则单块板会拖死整个作业。
            try:
                rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT,
                                    env=DEFAULT_ENV,
                                    timeout=tmax * 4 + 600).returncode
            except subprocess.TimeoutExpired:
                fh.write('\n!! 外层硬超时 %ds\n' % (tmax + 1800))
                log('%-22s r%d 硬超时 %ds，丢弃本轮' % (board, rd, tmax * 4 + 600))
                rc = 124
        if not os.path.exists(p):
            log('%-22s r%d 无产物（rc=%d）' % (board, rd, rc))
            break
        # 复算
        vp = p + '.verify.json'
        try:
            subprocess.run([PY, VERIFY, '--dump', dump, '--plan', p,
                            '--out', vp], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, env=DEFAULT_ENV,
                           timeout=3600)
        except subprocess.TimeoutExpired:
            log('%-22s r%d 复算超时，跳过本轮' % (board, rd))
            break
        v = jl(vp) if os.path.exists(vp) else {}
        errs = len(v.get('errors') or [])
        f = sum(1 for e in jl(p) if e.get('failed'))
        log('%-22s r%d: failed=%-3d errors=%-2d %.0fs'
            % (board, rd, f, errs, time.time() - t0))
        # 选优口径（K92）：先比未布数，再比间距错误
        score = (f, errs)
        if best is None or score < best[0]:
            best = (score, p, errs)
            prev = p
        else:
            prev = p          # seed 仍用最新一轮，但 best 保留
        if score == (0, 0):
            break
    if best is None:
        s = dict(board=board, ok=False, why='no plan produced')
        json.dump(s, open(summ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return s

    (f, _e), pbest, errs = best
    # 安装为 plan_final
    import shutil
    if os.path.abspath(pbest) != os.path.abspath(plan):
        shutil.copy2(pbest, plan)
    vfinal = pbest + '.verify.json'
    if os.path.exists(vfinal):
        shutil.copy2(vfinal, os.path.join(od, 'verify.json'))
    pj = jl(plan)
    s = dict(board=board, ok=(errs == 0), failed=f, errors=errs,
             nets=len(pj),
             segs=sum(len(e.get('lines') or []) for e in pj),
             vias=sum(len(e.get('vias') or []) for e in pj),
             plan=plan, secs=round(time.time() - t0, 1),
             at=time.strftime('%Y-%m-%d %H:%M:%S'))
    json.dump(s, open(summ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--boards', default='')
    ap.add_argument('--workers', type=int, default=0)
    ap.add_argument('--time', type=int, default=7200)
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--no-seed', action='store_true', help='忽略 seeds/ 目录，整板从零布')
    a = ap.parse_args()

    global PY
    PY = find_python()
    if not PY:
        log('!! 找不到带 numpy+scipy 的 Python；可用 PCBROUTE_PYTHON 环境变量指定')
        return 3
    log('解释器: %s' % PY)

    if a.boards:
        boards = [x.strip() for x in a.boards.split(',') if x.strip()]
    else:
        boards = sorted(os.path.basename(p)[:-5]
                        for p in glob.glob(os.path.join(DUMPS, '*.json')))
    if not boards:
        log('!! dumps/ 下没有板')
        return 2
    workers = a.workers or max(1, (os.cpu_count() or 4) - 1)
    log('云上布线：%d 块板，并发 %d，每块 --time %d --rounds %d'
        % (len(boards), workers, a.time, a.rounds))
    if a.dry:
        for b in boards:
            log('   %s' % b)
        return 0

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run_board, b, a.time, a.rounds, a.resume,
                          not a.no_seed): b
                for b in boards}
        for fu in as_completed(futs):
            b = futs[fu]
            try:
                results.append(fu.result())
            except Exception as ex2:
                log('%-22s !! 异常 %s' % (b, ex2))
                results.append(dict(board=b, ok=False, why=str(ex2)))

    # 汇总
    os.makedirs(OUT, exist_ok=True)
    json.dump(results, open(os.path.join(OUT, '_all_summary.json'), 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=1)
    nok = sum(1 for r in results if r.get('ok'))
    nfail = sum(1 for r in results if not r.get('ok'))
    log('=' * 66)
    log('完成 %d 块：errors=0 的 %d 块，仍有间距或失败的 %d 块，用时 %.0f 分钟'
        % (len(results), nok, nfail, (time.time() - t0) / 60))
    log('%-22s %7s %8s %7s' % ('板', 'failed', 'errors', '网数'))
    for r in sorted(results, key=lambda x: -(x.get('failed') or 0)):
        log('%-22s %7s %8s %7s'
            % (r.get('board'), r.get('failed'), r.get('errors'), r.get('nets')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
