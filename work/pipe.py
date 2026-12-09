#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""流水线：离线布线在跑的同时，串行把「已就绪」的板子写进 EDA。

用户口径（2026-12-09）：一边处理一边应用；后台并发规划全部要处理的板子。

子命令：
  apply-loop  反复扫描「有计划且修改后间距新增=0」的板子，逐块写回（含铺铜重建 + DRC）
  power-loop  对仍有电源未连的板子串行做电源收尾（power_finish.py），做完再重建铺铜 + DRC
  status      汇总当前每块板的状态

写板失败（连接器超时/ACTION_BUSY）时：等 120s 重试，连续 3 次才记 failed；
daemon 卡死时最多每 10 分钟重启一次 daemon（**绝不碰 lceda-pro**，K80/K87）。
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import res_all as R                     # noqa: E402
import power_finish as P                # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUTD = R.OUTD


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def sh(cmd, timeout=None):
    return subprocess.run(cmd, env=ENV, timeout=timeout).returncode


def gate(b):
    p = os.path.join(OUTD, b, 'clearance_gate.json')
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def applied(b):
    return os.path.exists(os.path.join(OUTD, b, 'applied.json'))


def failed(b):
    return os.path.exists(os.path.join(OUTD, b, 'apply_failed.json'))


def ready_boards():
    out = []
    for b in R.residuals():
        if not os.path.exists(os.path.join(OUTD, b, 'plan_r1.json')):
            continue
        if applied(b) or failed(b):
            continue
        g = gate(b) or {}
        new = g.get('new')
        new = new if isinstance(new, int) else len(new or [])
        if new == 0:
            out.append((b, 0))
        else:
            out.append((b, new))
    out.sort(key=lambda t: (t[1] != 0, t[0]))
    return out


def daemon_alive():
    r = subprocess.run(['easyeda', 'health'], capture_output=True, text=True,
                       env=ENV, timeout=90)
    return ('connector 1' in (r.stdout or '')) or ('就绪' in (r.stdout or ''))


def restart_daemon():
    log('!! 重启 daemon（不碰 lceda-pro）')
    subprocess.run(['easyeda', 'daemon', 'stop'], env=ENV, timeout=120,
                   capture_output=True)
    time.sleep(3)
    subprocess.Popen(['easyeda', 'daemon', 'start'], env=ENV,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(12):
        time.sleep(10)
        try:
            if daemon_alive():
                log('   daemon 已恢复')
                return True
        except Exception:
            pass
    return False


def apply_loop(power_after=False):
    tried = {}
    last_restart = 0.0
    while True:
        todo = ready_boards()
        if not todo:
            log('没有可写的板子，退出 apply-loop')
            return 0
        b, badnew = todo[0]
        if badnew:
            log('%-18s 有 %d 处新增间距，隔离（需收紧模型重布）' % (b, badnew))
            json.dump({'at': time.strftime('%Y-%m-%d %H:%M'), 'new': badnew},
                      open(os.path.join(OUTD, b, 'apply_failed.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False)
            continue
        log('写板 %s（剩余 %d 块）' % (b, len(todo)))
        if not os.path.exists(os.path.join(OUTD, b, 'changed.json')):
            log('  %s 缺 changed.json，先做几何 diff' % b)
            sh([sys.executable, 'work/res_all.py', 'diff', b])
        rc = sh([sys.executable, 'work/res_all.py', 'apply', b])
        if rc == 0:
            log('  %s 写板+复核完成' % b)
            if power_after:
                log('  %s 电源收尾' % b)
                sh([sys.executable, 'work/power_finish.py', b, '--rounds', '2'])
                sh([sys.executable, 'work/res_all.py', 'check', b])
            continue
        n = tried.get(b, 0) + 1
        tried[b] = n
        log('  %s 写板失败 rc=%s（第 %d 次）' % (b, rc, n))
        if n >= 3:
            json.dump({'at': time.strftime('%Y-%m-%d %H:%M'), 'rc': rc, 'tries': n},
                      open(os.path.join(OUTD, b, 'apply_failed.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False)
            continue
        # rc==3 是本地数据缺失（changed/plan/seed），与 EDA 无关，重启 daemon 无益（K80/K90）
        if rc != 3 and not daemon_alive() and time.time() - last_restart > 600:
            restart_daemon()
            last_restart = time.time()
        time.sleep(120)


def power_loop(boards=None):
    if not boards:
        res = json.load(open(R.RES_NOW, encoding='utf-8')) if os.path.exists(R.RES_NOW) else {}
        boards = [b for b, v in res.items()
                  if (v.get('pwr_pads') or 0) > 0 or (v.get('pwr_vias') or 0) > 0]
        boards.sort()
    log('电源收尾 %d 块：%s' % (len(boards), ','.join(boards)))
    for b in boards:
        if R.residuals().get(b):
            log('  %-18s 还有信号残网，跳过电源' % b)
            continue
        log('  %s 电源收尾' % b)
        rc = sh([sys.executable, 'work/power_finish.py', b, '--rounds', '2'])
        log('  %s power rc=%s' % (b, rc))
        sh([sys.executable, 'work/res_all.py', 'check', b])
    return 0


def do_status():
    res = json.load(open(R.RES_NOW, encoding='utf-8')) if os.path.exists(R.RES_NOW) else {}
    for b in sorted(res):
        v = res[b]
        plan = os.path.exists(os.path.join(OUTD, b, 'plan_r1.json'))
        print('  %-18s 信号残网%-3d 电源脚%-4s 计划=%-5s 已写=%-5s 失败=%s'
              % (b, len(v.get('unconnected_sig') or []), v.get('pwr_pads'),
                 plan, applied(b), failed(b)))
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] == 'status':
        return do_status()
    if a[0] == 'apply-loop':
        return apply_loop('--power' in a)
    if a[0] == 'power-loop':
        bs = a[a.index('--boards') + 1].split(',') if '--boards' in a else None
        return power_loop(bs)
    print(__doc__)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
