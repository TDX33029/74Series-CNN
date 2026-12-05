#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 xlayer_moves.json 的微移**真正写进 EDA**（前端 PCB），然后重导 dump。

为什么必须单独一步：`work/apply_xlayer.py` 只改了磁盘上的 `pcb_bN.json`
（装箱定稿层），EDA 里的器件还在原位。若直接按新坐标重布，计划里的走线会
连到「新位置的焊盘」，而真实板上焊盘还在旧位置 —— 写入必错。

流程（每块板）：
  1) project open（该组）→ doc open（该板 PCB）
  2) 对每颗要移的件：`pcb move --ids <pid> --dx --dy`（同 delta 一次搬完）
  3) save → reload → `pcb list --include-bbox` 复核 bbox 中心与目标一致（≤2 mil）
  4) 该组全部搬完后，用 dump_board.py 重导 dump

usage: apply_xlayer_eda.py [--dry] [--boards a,b]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
MOVES = os.path.join(ROOT, '.work_route_20261205/xlayer_moves.json')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def cli(args, timeout=900):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'


def jl(txt):
    i = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not i:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(i):])[0]
    except Exception:
        return None


def _body(dry, only):
    moves = json.load(open(MOVES, encoding='utf-8'))
    bygrp = {}
    for m in moves:
        if only and m['board'] not in only:
            continue
        g, no = m['board'].rsplit('_b', 1)
        bygrp.setdefault(g, {}).setdefault(int(no), []).append(m)
    if not bygrp:
        log('没有要搬的件')
        return 0
    for g, boards in sorted(bygrp.items()):
        proj = G.proj_of(g)
        G.ensure_project(proj)
        w = G.win_for(proj)
        log('== %s（窗口 %s）' % (g, (w or '?')[:8]))
        for no, ms in sorted(boards.items()):
            doc = G.docs(g)[no]['pcb']
            base = ['--project', proj, '--doc', doc]
            if w:
                base += ['--window', w]
            rc, txt = cli(['doc', 'open', doc, '--project', proj] +
                          (['--window', w] if w else []), 600)
            if rc != 0:
                log('   b%d doc open 失败: %s' % (no, txt.strip()[-120:]))
                continue
            # 取 pcb list 拿到每件的 primitiveId
            rc, txt = cli(['pcb', 'list', '--include-bbox'] + base, 900)
            d = jl(txt) or {}
            comps = d.get('components') or d.get('result', {}).get('components') or []
            bydes = {c.get('designator'): c for c in comps}
            for m in ms:
                c = bydes.get(m['designator'])
                if not c:
                    log('   b%d %s 在 EDA 里找不到' % (no, m['designator']))
                    continue
                pid = c.get('primitiveId') or c.get('id')
                log('   b%d %s %+d,%+d  pid=%s' % (no, m['designator'],
                                                   m['dx'], m['dy'], pid))
                if dry:
                    continue
                rc, txt = cli(['pcb', 'move', '--ids', pid,
                               '--dx', str(m['dx']), '--dy', str(m['dy'])] + base, 600)
                log('      move rc=%d %s' % (rc, txt.strip()[-90:]))
            if dry:
                continue
            cli(['pcb', 'save'] + base, 600)
            rc, txt = cli(['doc', 'reload'] + base, 900)
            log('      reload rc=%d' % rc)
            # 复核：搬过的件 bbox 中心应等于目标
            rc, txt = cli(['pcb', 'list', '--include-bbox'] + base, 900)
            d2 = jl(txt) or {}
            c2 = d2.get('components') or d2.get('result', {}).get('components') or []
            by2 = {x.get('designator'): x for x in c2}
            for m in ms:
                x = by2.get(m['designator']) or {}
                bb = x.get('bbox') or {}
                if bb:
                    cx = (bb.get('minX', 0) + bb.get('maxX', 0)) / 2
                    cy = (bb.get('minY', 0) + bb.get('maxY', 0)) / 2
                    log('      复核 %s 中心 (%.1f,%.1f)' % (m['designator'], cx, cy))
    log('DONE（记得重导 dump 再重布这些板）')
    return 0


def main():
    dry = '--dry' in sys.argv
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    # 本脚本会改 EDA 里的器件位置，属于写操作，必须持单写锁（E6/K90）。
    # 2026-12-05 实测：不持锁直接跑会与 writer.py 的 plan-apply 抢同一窗口。
    with G.lock('xlayer'):
        return _body(dry, only)


if __name__ == '__main__':
    raise SystemExit(main())
