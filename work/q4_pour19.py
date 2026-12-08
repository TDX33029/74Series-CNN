#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量铺铜（信号已定稿的老板）：每板 6 层 F1 + 岛过孔 + rebuild + DRC。

用法：python work/q4_pour19.py [--only a,b]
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
MAIN = '86c1d8c59be2462ebb49fab075a5c297'
P1129 = 'f915e75a7ef6476a9362d994bfcd2727'
PB = '.work_b05r_route_20261202/pour_board.py'
OUT = '.work_route_20261205/pour_q4'

BOARDS = [
    ('B01_SUPERVISOR', '564310954c577de3', MAIN),
    ('B03-1_MEMORY', 'd760df1fa8af5bfc', MAIN),
    ('B03-2_MEMORY', '7f08bbdec72478d8', MAIN),
    ('B03-5_MEMORY', '42f9160329b94bb4', MAIN),
    ('B03-6_MEMORY', 'e4b2cb67c3463844', MAIN),
    ('B03-7_MEMORY', '046a237b7518687e', MAIN),
    ('B11-1_BUSFAB', '5f343c18d39c83a3', MAIN),
    ('B11-2_BUSFAB', '2e26629e9e9ccc81', MAIN),
    ('B12-2_HOSTIO', '0a492c0aa955e7cc', MAIN),
    ('B12-3_HOSTIO', '19fcdf94ef2e226b', MAIN),
    ('B04R_CONV1-1', 'e24a9142b0f38e03', P1129),
    ('B04R_CONV1-3', '6fe8357523c65649', P1129),
    ('B04R_CONV1-4', '76a12f9e9bce6469', P1129),
    ('B04R_CONV1-6', '9c7a15c5a39b6fee', P1129),
    ('B04R_CONV1-7', '64bc482d19916713', P1129),
    ('B04R_CONV1-9', '7c0b6e54ace01c56', P1129),
    ('B04R_CONV1-10', '74a6e2263e1c025f', P1129),
    ('B04R_CONV1-11', '59cd0b445c5584b0', P1129),
]


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def counts(d):
    if isinstance(d.get('counts'), dict):
        return d['counts']
    r = d.get('result') or d
    if r.get('passed') is True and not (r.get('violations') or []):
        return {}
    return {'?': 1}


def main():
    a = sys.argv[1:]
    want = set()
    if '--only' in a:
        want = {x.strip() for x in a[a.index('--only') + 1].split(',') if x.strip()}
    bad = []
    for name, pcb, proj in BOARDS:
        if want and name not in want:
            continue
        t0 = time.time()
        with eda_lock(timeout=7200, tag='q4-pour'):
            r = subprocess.run(['python', PB, pcb, os.path.join(OUT, name),
                                '--project', proj],
                               capture_output=True, text=True, encoding='utf-8',
                               errors='replace', env=ENV, timeout=1800)
        tail = (r.stdout or '')[-200:].replace('\n', ' | ')
        c = {}
        try:
            s = open(os.path.join(OUT, name, 'pour_drc.json'), encoding='utf-8',
                     errors='replace').read()
            i = s.find('{')
            c = counts(json.JSONDecoder().raw_decode(s[i:])[0])
        except Exception:
            pass
        ok = (r.returncode == 0) and not c.get('Clearance Error')
        log('%-16s %-5s %4.0fs drc=%s' % (name, 'OK' if ok else 'FAIL',
                                          time.time() - t0, c))
        if not ok:
            bad.append((name, c, tail[-120:]))
    log('POUR DONE 失败 %d: %s' % (len(bad), [b[0] for b in bad]))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
