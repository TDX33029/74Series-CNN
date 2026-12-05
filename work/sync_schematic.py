#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把原理图里 4 个连接器的引脚网改成新网表（书页模型）。

原理图是网表的权威：PCB 焊盘改了但原理图没改，导出网表就是错的。
做法：导出现场网表 → 与目标逐脚比对 → 对不一致的脚
      `sch disconnect --pin Jx:pp` + `sch connect --pin Jx:pp --kind net_label --net N`。
      目标为空（不用的脚）→ 只 disconnect。

usage: sync_schematic.py [--dry] [--boards 1,2,3,4]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, 'work')
from eda_exec import _win        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PRJ = '2a6c04d9a5634c1a9af943051daac1b3'
SCH = {'1': '7b9bcb4e2a7bb4b7', '2': '7acf8b25c05ff1f7',
       '3': 'e74c8b81fd975c91', '4': '6b499198b3846a0f'}
POWER = {'GND', '+5V', '+VLED'}
TARGET = 'work/B05_conn_target.json'
LOG = '.work_b05_fix_20261205/schematic_sync.log'


def log(s):
    line = '[%s] %s' % (time.strftime('%H:%M:%S'), s)
    print(line, flush=True)
    open(LOG, 'a', encoding='utf-8').write(line + '\n')


def run(args, timeout=900):
    w = _win()
    r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', env=ENV,
                       timeout=timeout)
    return r.returncode, ((r.stdout or '') + (r.stderr or ''))


def jl(txt):
    i = txt.find('{')
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def export(doc):
    rc, txt = run(['sch', 'netlist', '--project', PRJ, '--doc', doc])
    d = jl(txt) or {}
    p = (d.get('result') or {}).get('artifactPath')
    if not p:
        raise RuntimeError('netlist 导出失败: ' + txt[-300:])
    return json.load(open(p, encoding='utf-8'))


def pins(nl):
    out = {}
    for k, c in (nl.get('components') or {}).items():
        de = (c.get('props') or {}).get('Designator')
        if de in ('J1', 'J2', 'J3', 'J4'):
            out[de] = {p: (v.get('net') or '') for p, v in (c.get('pinInfoMap') or {}).items()}
    return out


def target_of(board):
    t = json.load(open(TARGET, encoding='utf-8'))[board]
    out = {}
    for face in ('f1', 'f2'):
        for d, m in (t.get(face) or {}).items():
            out[d] = {k: (v or '') for k, v in m.items()}
    return out


def diff(board):
    cur = pins(export(SCH[board]))
    tgt = target_of(board)
    plan = []
    for d in sorted(tgt):
        if d not in cur:
            log('  !! 原理图里没有 %s' % d)
            continue
        for p in sorted(tgt[d], key=int):
            want = tgt[d][p]
            have = cur[d].get(p, '')
            if have != want:
                plan.append((d, p, have, want))
    return plan


def apply(board, plan):
    ok = bad = 0
    for d, p, have, want in plan:
        pin = '%s:%s' % (d, p)
        if have:
            rc, txt = run(['sch', 'disconnect', '--pin', pin, '--project', PRJ,
                           '--doc', SCH[board]], timeout=300)
            if rc != 0:
                bad += 1
                log('  disconnect 失败 %s: %s' % (pin, txt.strip()[-120:]))
                continue
        if want:
            rc, txt = run(['sch', 'connect', '--pin', pin, '--kind', 'net_label',
                           '--net', want, '--project', PRJ, '--doc', SCH[board]],
                          timeout=300)
            if rc != 0:
                bad += 1
                log('  connect 失败 %s -> %s: %s' % (pin, want, txt.strip()[-120:]))
                continue
        ok += 1
        if ok % 25 == 0:
            log('  板%s %d/%d' % (board, ok, len(plan)))
    run(['sch', 'save', '--project', PRJ, '--doc', SCH[board]])
    return ok, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--boards', default='1,2,3,4')
    a = ap.parse_args()
    log('=== 原理图连接器同步 dry=%s' % a.dry)
    total = 0
    for b in [x.strip() for x in a.boards.split(',')]:
        run(['doc', 'switch', SCH[b], '--project', PRJ])
        plan = diff(b)
        log('板%s: 需改 %d 脚 %s' % (b, len(plan), {}))
        if a.dry or not plan:
            continue
        ok, bad = apply(b, plan)
        total += ok
        log('板%s: 完成 %d, 失败 %d' % (b, ok, bad))
        left = diff(b)
        log('板%s: 改完复核 剩余不一致 %d' % (b, len(left)))
        for d, p, have, want in left[:5]:
            log('   %s:%s 仍为 %r 目标 %r' % (d, p, have, want))
    log('=== 结束，共改 %d 脚' % total)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
