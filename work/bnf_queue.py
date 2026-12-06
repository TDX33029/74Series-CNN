#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""难网攻坚队列（K127 硬网先布）：按 failed 降序逐块跑 `bad_net_first.py`。

## 为什么需要队列脚本

K99 纪律：**写板器在跑时，路由并发必须 ≤1**。
所以这个脚本自己带「单实例」互斥（`bnf.pid`），并且**串行**跑，
块与块之间重新扫描磁盘状态（中途崩了直接重跑即可续上）。

## 选板顺序（可复现，不靠人工记）

1. 先跑 `failed` 最多的（改善空间最大）
2. 跳过：
   * `apply_apply_summary.json` 里 `drc.Clearance Error > 0`（铜已写但有真间距，先修再攻）
   * 已经被 `bad_net_first.py` 跑过且没有改善的（`bnf_summary.json` 的 `improved=false`）
   * `--skip` 显式指定的
3. 每块跑完立刻复算 + 若更优则安装（`promote_plan.py` 语义）并清 apply summary 触发重写

usage:
  bnf_queue.py [--min-failed 10] [--time 7200] [--rounds 3] [--dry]
               [--skip a,b] [--only B08A]
"""
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
BNF = os.path.join(ROOT, '.work_route_20261205/out_bnf')
PIDF = os.path.join(ROOT, '.work_route_20261205/bnf.pid')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
SCRIPT = os.path.join(ROOT, 'work/bad_net_first.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def alive(pid):
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command',
                              'if (Get-Process -Id %d -ErrorAction SilentlyContinue) '
                              '{"Y"} else {"N"}' % pid],
                             capture_output=True, text=True, timeout=30)
        return 'Y' in (out.stdout or '')
    except Exception:
        return False


def have_pid():
    if not os.path.exists(PIDF):
        return None
    try:
        pid = int(open(PIDF).read().split()[0])
    except Exception:
        return None
    if alive(pid):
        return pid
    try:
        os.remove(PIDF)
    except Exception:
        pass
    return None


def candidates(min_failed, only, skip):
    rows = []
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        if not os.path.isdir(d):
            continue
        b = os.path.basename(d.rstrip('/\\'))
        if b in skip:
            continue
        if only and not b.startswith(only):
            continue
        pf = os.path.join(d, 'plan_final.json')
        if not os.path.exists(pf):
            continue
        try:
            pj = json.load(open(pf, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(pj, list):
            continue
        f = sum(1 for e in pj if e.get('failed'))
        if f < min_failed:
            continue
        # 已有真间距的板先别攻（修完再攻）
        ap = os.path.join(d, 'apply_apply_summary.json')
        if os.path.exists(ap):
            try:
                a = json.load(open(ap, encoding='utf-8'))
                drc = a.get('drc') if isinstance(a, dict) else None
                if isinstance(drc, dict) and (drc.get('Clearance Error') or 0) > 0:
                    continue
            except Exception:
                pass
        # 已跑过且没改善的跳过
        sm = os.path.join(BNF, b, 'bnf_summary.json')
        if os.path.exists(sm):
            try:
                s = json.load(open(sm, encoding='utf-8'))
                if s.get('improved') is False:
                    continue
            except Exception:
                pass
        if not os.path.exists(os.path.join(DUMPS, b + '.json')):
            continue
        rows.append((f, len(pj), b))
    rows.sort(reverse=True)
    return rows


def install_if_better(b, best_plan, best_fail):
    """best_plan 比当前 plan_final 更优 → 安装（并清 apply summary 触发重写）。"""
    od = os.path.join(OUT, b)
    pf = os.path.join(od, 'plan_final.json')
    cur = json.load(open(pf, encoding='utf-8'))
    cur_f = sum(1 for e in cur if e.get('failed'))
    if best_fail >= cur_f:
        log('  未优于当前（%d vs %d），不安装' % (best_fail, cur_f))
        return False
    new = json.load(open(best_plan, encoding='utf-8'))
    if len(new) != len(cur):
        log('  ⚠ 网数 %d != 原 %d，拒绝安装（K124）' % (len(new), len(cur)))
        return False
    import shutil
    shutil.copy2(pf, pf + '.bak_bnf')
    shutil.copy2(best_plan, pf)
    # 同步 route_summary
    rs = os.path.join(od, 'route_summary.json')
    if os.path.exists(rs):
        try:
            r = json.load(open(rs, encoding='utf-8'))
            if isinstance(r, dict):
                r['errors'] = 0
                r['error_list'] = []
                r['failed'] = best_fail
                r['installed_by'] = 'bnf_queue %s' % time.strftime('%Y-%m-%d %H:%M')
                json.dump(r, open(rs, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as ex:
            log('  !! 更新 route_summary 失败: %s' % ex)
    ap = os.path.join(od, 'apply_apply_summary.json')
    if os.path.exists(ap):
        os.remove(ap)
    log('  ✅ 已安装（failed %d -> %d），apply summary 已清除待重写' % (cur_f, best_fail))
    return True


def run_one(b, tmax, rounds):
    od = os.path.join(BNF, b)
    log('== %s' % b)
    p = subprocess.run([sys.executable, SCRIPT, b, '--min-edge', '1500',
                        '--time', str(tmax), '--rounds', str(rounds)],
                       cwd=ROOT, env=ENV)
    sm = os.path.join(od, 'bnf_summary.json')
    if p.returncode != 0:
        log('  bad_net_first 返回 %d（无改善或产物缺失）' % p.returncode)
    if not os.path.exists(sm):
        return False
    s = json.load(open(sm, encoding='utf-8'))
    log('  结果: base_fail=%s best_fail=%s errors=%s'
        % (s.get('base_fail'), s.get('best_fail'), s.get('best_errors')))
    if s.get('best_errors') == 0 and s.get('best_fail') is not None:
        return install_if_better(b, s['plan'], s['best_fail'])
    log('  仍有 %s 处间距，不安装' % s.get('best_errors'))
    return False


def main():
    tmax = 7200
    rounds = 3
    min_failed = 10
    only = ''
    skip = set()
    if '--time' in sys.argv:
        tmax = int(sys.argv[sys.argv.index('--time') + 1])
    if '--rounds' in sys.argv:
        rounds = int(sys.argv[sys.argv.index('--rounds') + 1])
    if '--min-failed' in sys.argv:
        min_failed = int(sys.argv[sys.argv.index('--min-failed') + 1])
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    if '--skip' in sys.argv:
        skip = set(x.strip() for x in sys.argv[sys.argv.index('--skip') + 1].split(',') if x.strip())
    dry = '--dry' in sys.argv

    pid = have_pid()
    if pid:
        log('已有 bnf 队列在跑（pid %d），本次退出' % pid)
        return 5
    rows = candidates(min_failed, only, skip)
    log('候选 %d 块（failed>=%d）：' % (len(rows), min_failed))
    for f, n, b in rows:
        print('   %-20s failed=%-3d 网=%d' % (b, f, n))
    if dry or not rows:
        return 0

    open(PIDF, 'w').write('%d %f\n' % (os.getpid(), time.time()))
    try:
        ok = 0
        for f, n, b in rows:
            if have_pid() != os.getpid():
                log('!! 互斥文件被别人改了，停止')
                break
            try:
                if run_one(b, tmax, rounds):
                    ok += 1
            except Exception as ex:
                log('  !! %s 异常: %s' % (b, ex))
        log('队列结束：%d/%d 块有改善并安装' % (ok, len(rows)))
    finally:
        try:
            if have_pid() == os.getpid():
                os.remove(PIDF)
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
