#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重启后重新导出 10 块残网板的 dump（云端布线的输入）。

为什么要重导：这些板今天刚写过电源缝合铜，磁盘/云端里的旧 dump 缺那批
过孔和短线；按旧 dump 布线会把新线画进已有铜里（K68/K100 那类悬空铜）。

用法（EDA 已启动且工程可打开）：
  python work/q4_dump10.py            # 全部 10 块
  python work/q4_dump10.py --boards B01_SUPERVISOR,B03-2_MEMORY
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
from edalock import eda_lock  # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = os.path.join(ROOT, '.work_route_20261205/dumps')
RESUME = os.path.join(ROOT, '.work_route_20261205/q4_resume.json')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1200):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def jl(t):
    i = t.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def live_window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    w = ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return w[0]['windowId'] if w else None


def main():
    a = sys.argv[1:]
    want = set()
    if '--boards' in a:
        want = {x.strip() for x in a[a.index('--boards') + 1].split(',') if x.strip()}
    d = json.load(open(RESUME, encoding='utf-8'))
    boards = d['signal_rework']
    boards = {k: v for k, v in boards.items() if not want or k in want}
    os.makedirs(OUT, exist_ok=True)

    win = live_window()
    if not win:
        log('!! 没有 EDA 窗口（先启动 lceda-pro + daemon）')
        return 2
    log('window %s' % win)

    cur = None
    bad = []
    for b, meta in boards.items():
        proj, pcb = meta['proj'], meta['pcb']
        with eda_lock(timeout=3600, tag='q4-dump'):
            if proj != cur:
                rc, so = call(['project', 'open', '--project-uuid', proj,
                               '--window', win, '--allow-discard-unsaved',
                               '--skip-version-check'], 900)
                if not (jl(so) or {}).get('result'):
                    log('!! 打开工程 %s 失败: %s' % (proj[:8], so[-160:]))
                    bad.append((b, 'project open'))
                    continue
                cur = proj
                log('工程 %s 已打开' % proj[:8])
            rc, so = call(['pcb', 'dump', '--include-copper', '--doc', pcb,
                           '--window', win], 1200)
            data = jl(so)
            if not data:
                log('!! %s dump 失败 rc=%s %s' % (b, rc, so[-160:]))
                bad.append((b, 'dump rc=%s' % rc))
                continue
            p = os.path.join(OUT, b + '.json')
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False)
            co = data.get('copper') or {}
            log('%-16s 器件 %d 走线 %d 过孔 %d -> %s'
                % (b, len(data.get('components') or []),
                   len(co.get('lines') or []), len(co.get('vias') or []),
                   os.path.basename(p)))
    log('DONE 失败 %d: %s' % (len(bad), bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
