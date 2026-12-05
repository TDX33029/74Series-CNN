#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run raw eda.* JS through the third-party connector (`easyeda debug exec`) and return JSON.

The official bridge (49620) has no window registered in the current EDA session, so
all board edits go through this escape hatch.  Every call takes the EDA write lock.

usage:
  from eda_exec import ex
  r = ex("return {n: 1}")
"""
import json
import os
import subprocess
import sys
import time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
from edalock import eda_lock       # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PRJ = '2a6c04d9a5634c1a9af943051daac1b3'


def _win():
    r = subprocess.run(['easyeda', 'health'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=120)
    s = (r.stdout or '') + (r.stderr or '')
    i = s.find('{')
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    ws = ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    for w in ws:
        if (w.get('context') or {}).get('projectUuid') == PRJ:
            return w['windowId']
    return ws[0]['windowId'] if ws else None


def ex(code, timeout=120, doc='', tries=2):
    """Run code (a JS body, `return ...` at the end) on the active document."""
    last = None
    for _ in range(tries):
        w = _win()
        if not w:
            time.sleep(5)
            continue
        args = ['easyeda', 'debug', 'exec', '--window', w, '--timeout', str(timeout),
                '--code', code]
        if doc:
            args += ['--project', PRJ, '--doc', doc]
        r = subprocess.run(args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout + 60)
        s = (r.stdout or '') + (r.stderr or '')
        i = s.find('{')
        if i < 0:
            last = {'ok': False, 'error': s[-300:]}
            continue
        try:
            d = json.JSONDecoder().raw_decode(s[i:])[0]
        except Exception:
            last = {'ok': False, 'error': s[-300:]}
            continue
        if d.get('ok'):
            return (d.get('result') or {}).get('value')
        last = d.get('error') or d
        time.sleep(2)
    raise RuntimeError('eda exec failed: %s' % str(last)[:400])


def js(o):
    return json.dumps(o, ensure_ascii=False)
