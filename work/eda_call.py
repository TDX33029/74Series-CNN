#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run one easyeda CLI command inside the single-writer EDA lock, pinned to my window.

usage: eda_call.py <easyeda args...>
       eda_call.py --out file.json <easyeda args...>

The window id is resolved by work/mywin.py (never the user's BM1746N1) and
re-resolved on retry, because the connector re-registers with a new id after a
project or document switch.
"""
import os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock          # noqa: E402
from mywin import my_window            # noqa: E402


def main():
    args = sys.argv[1:]
    out = None
    if args[:1] == ['--out']:
        out = args[1]
        args = args[2:]
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    txt = ''
    with eda_lock(timeout=7200, tag='call'):
        for i in range(6):
            try:
                w = my_window()
            except Exception as e:
                print('wait window', i + 1, str(e)[:90], flush=True)
                time.sleep(8)
                continue
            try:
                r = subprocess.run(['easyeda'] + args + ['--window', w],
                                   capture_output=True, text=True, encoding='utf-8',
                                   errors='replace', env=env, timeout=1800)
                rc, txt = r.returncode, (r.stdout or '') + (r.stderr or '')
            except subprocess.TimeoutExpired as e:
                rc, txt = 124, (e.stdout or '') + 'TIMEOUT'
            if out:
                open(out, 'w', encoding='utf-8').write(txt)
            if rc == 0:
                break
            print('retry', i + 1, (txt.strip().splitlines() or [''])[-1][:110], flush=True)
            time.sleep(5)
    if not out:
        print(txt)
    return rc


if __name__ == '__main__':
    sys.exit(main())
