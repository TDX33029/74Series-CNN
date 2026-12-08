#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集电源缝合规划的输入：每板一份 fresh dump_clean + 真实 DRC。

输出：.work_route_20261205/q4_power/<board>/dump_clean_0.json + drc_0.json

只读（dump + drc），不写板、不删任何东西。

用法：
  python work/q4_power_collect.py                 # 全部 46 块
  python work/q4_power_collect.py --groups B05A   # 按组
  python work/q4_power_collect.py --only a,b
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
from edalock import eda_lock  # noqa: E402
import groups as G  # noqa: E402
import power_vias as P  # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = os.path.join(ROOT, '.work_route_20261205/q4_power')
BOARDS = os.path.join(ROOT, '.work_route_20261205/power/boards.txt')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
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
    only = set()
    if '--only' in a:
        only = {x.strip() for x in a[a.index('--only') + 1].split(',') if x.strip()}
    grp = None
    if '--groups' in a:
        grp = a[a.index('--groups') + 1]

    boards = [x.strip() for x in open(BOARDS, encoding='utf-8') if x.strip()]
    if grp:
        boards = [b for b in boards if b.startswith(grp)]
    if only:
        boards = [b for b in boards if b in only]
    os.makedirs(OUT, exist_ok=True)

    win = live_window()
    if not win:
        log('!! 没有 EDA 窗口')
        return 2
    log('window %s / 待采集 %d 板' % (win, len(boards)))

    cur = None
    bad = []
    for i, b in enumerate(boards, 1):
        g = b.rsplit('_b', 1)[0]
        proj = G.proj_of(g)
        pcb = G.docs(g)[int(b.rsplit('_b', 1)[1])]['pcb']
        d = os.path.join(OUT, b)
        os.makedirs(d, exist_ok=True)
        try:
            with eda_lock(timeout=3600, tag='q4-power-collect'):
                if proj != cur:
                    for attempt in range(3):
                        rc, so = call(['project', 'open', '--project-uuid', proj,
                                       '--window', win, '--allow-discard-unsaved',
                                       '--skip-version-check'], 900)
                        if (jl(so) or {}).get('result'):
                            break
                        time.sleep(8)
                    cur = proj
                    time.sleep(6)
                rc, so = call(['pcb', 'dump', '--include-copper', '--doc', pcb,
                               '--window', win], 1800)
                raw = jl(so)
                if not raw:
                    raise RuntimeError('dump rc=%s %s' % (rc, so[-120:]))
                rawp = os.path.join(d, 'dump_0.json')
                json.dump(raw, open(rawp, 'w', encoding='utf-8'), ensure_ascii=False)
                sl = P.fix_slivers(raw)
                json.dump(raw, open(os.path.join(d, 'dump_clean_0.json'), 'w',
                                    encoding='utf-8'), ensure_ascii=False)
                rc, so = call(['pcb', 'drc', '--json', '--doc', pcb, '--window', win], 1800)
                drc = jl(so)
                if not drc:
                    raise RuntimeError('drc rc=%s %s' % (rc, so[-120:]))
                json.dump(drc, open(os.path.join(d, 'drc_0.json'), 'w',
                                    encoding='utf-8'), ensure_ascii=False)
            co = raw.get('copper') or {}
            log('%-16s %2d/%d 器件 %3d 走线 %4d 孔 %3d sliver %d'
                % (b, i, len(boards), len(raw.get('components') or []),
                   len(co.get('lines') or []), len(co.get('vias') or []), sl))
        except Exception as e:
            log('%-16s FAIL %s' % (b, str(e)[:140]))
            bad.append(b)
    log('DONE 失败 %d: %s' % (len(bad), bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
