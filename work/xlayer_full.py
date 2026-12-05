#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""K100 的完整三步：把背面件微移写进 EDA → 重导 dump（→ 之后由 route 脚本重布）。

为什么必须合成一步：`apply_xlayer_eda.py`（写 EDA）与 `dump_board.py`（重导 dump）
各自持 edalock（跨进程不可重入），分开跑就得手工卡时序；而且这中间若插进
写板器，写板器会按**旧 dump 的焊盘位置**生成的计划去写新位置 —— 必错（K68/K100）。
所以这里一次持锁做完「搬件 + 存盘 + 重载 + 复核 bbox + 重导 dump」。

usage: xlayer_full.py [--dry] [--boards B06A_CONV2_b2,...]
"""
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
MOVES = os.path.join(ROOT, '.work_route_20261205/xlayer_moves.json')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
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
    ks = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not ks:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(ks):])[0]
    except Exception:
        return None


def comps_of(txt):
    d = jl(txt) or {}
    c = d.get('components')
    if c is None:
        c = (d.get('result') or {}).get('components')
    return c or []


def slivers(path):
    d = json.load(open(path, encoding='utf-8'))
    n = tot = 0
    for c in d.get('components') or []:
        for q in c.get('pads') or []:
            tot += 1
            if min(q.get('width') or 999, q.get('height') or 999) < 5:
                n += 1
    return n, tot


def main():
    dry = '--dry' in sys.argv
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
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
    bad = []
    for g, boards in sorted(bygrp.items()):
        proj = G.proj_of(g)
        G.ensure_project(proj)
        w = G.win_for(proj)
        log('== %s（窗口 %s）' % (g, (w or '?')[:8]))
        if not w:
            log('   !! 拿不到活窗口，跳过整组')
            bad.append((g, 'no window'))
            continue
        base = ['--project', proj, '--window', w]
        for no, ms in sorted(boards.items()):
            doc = G.docs(g)[no]['pcb']
            rc, txt = cli(['doc', 'open', doc] + base, 600)
            if rc != 0:
                log('   b%d doc open 失败: %s' % (no, txt.strip()[-120:]))
                bad.append(('%s_b%d' % (g, no), 'doc open'))
                continue
            rc, txt = cli(['pcb', 'list', '--include-bbox'] + base + ['--doc', doc], 900)
            bydes = {c.get('designator'): c for c in comps_of(txt)}
            for m in ms:
                c = bydes.get(m['designator'])
                if not c:
                    log('   b%d %s 在 EDA 里找不到' % (no, m['designator']))
                    bad.append(('%s_b%d/%s' % (g, no, m['designator']), 'not found'))
                    continue
                pid = c.get('primitiveId') or c.get('id')
                bb0 = c.get('bbox') or {}
                log('   b%d %-6s %+d,%+d pid=%s' % (no, m['designator'],
                                                    m['dx'], m['dy'], pid))
                if dry:
                    continue
                rc, txt = cli(['pcb', 'move', '--ids', pid, '--dx', str(m['dx']),
                               '--dy', str(m['dy'])] + base + ['--doc', doc], 600)
                log('      move rc=%d %s' % (rc, txt.strip().strip('{}')[-90:]))
            if dry:
                continue
            cli(['pcb', 'save'] + base + ['--doc', doc], 600)
            rc, txt = cli(['doc', 'reload'] + base + ['--doc', doc], 900)
            log('      save+reload rc=%d' % rc)
            # 复核 bbox 中心 == 目标（G4：拿不到 bbox 就判 FAIL，不许跳过）
            rc, txt = cli(['pcb', 'list', '--include-bbox'] + base + ['--doc', doc], 900)
            by2 = {x.get('designator'): x for x in comps_of(txt)}
            for m in ms:
                x = by2.get(m['designator']) or {}
                bb = x.get('bbox') or {}
                if not bb:
                    log('      !! %s 复核拿不到 bbox' % m['designator'])
                    bad.append(('%s_b%d/%s' % (g, no, m['designator']), 'no bbox'))
                    continue
                cx = (bb.get('minX', 0) + bb.get('maxX', 0)) / 2
                cy = (bb.get('minY', 0) + bb.get('maxY', 0)) / 2
                d = ((cx - m['new'][0]) ** 2 + (cy - m['new'][1]) ** 2) ** 0.5
                log('      复核 %-6s 中心 (%.1f,%.1f) 目标 (%.1f,%.1f) 差 %.2f mil'
                    % (m['designator'], cx, cy, m['new'][0], m['new'][1], d))
                if d > 2.0:
                    bad.append(('%s_b%d/%s' % (g, no, m['designator']),
                                'bbox off %.2f' % d))
            # 重导 dump（K71 的 sliver 自检照旧）
            dump = os.path.join(DUMPS, '%s_b%d.json' % (g, no))
            tmp = dump + '.new'
            rc, txt = cli(['pcb', 'dump'] + base + ['--doc', doc], 1800)
            if rc != 0:
                log('      dump 失败: %s' % txt.strip()[-120:])
                bad.append(('%s_b%d' % (g, no), 'dump'))
                continue
            open(tmp, 'w', encoding='utf-8').write(txt)
            s_new, tot = slivers(tmp)
            s_old = slivers(dump)[0] if os.path.exists(dump) else -1
            log('      dump pads=%d slivers old=%s new=%d' % (tot, s_old, s_new))
            if s_new:
                bad.append(('%s_b%d' % (g, no), 'sliver %d' % s_new))
                continue
            ts = time.strftime('%Y%m%d_%H%M%S')
            if os.path.exists(dump):
                shutil.copy2(dump, '%s.bak_%s' % (dump, ts))
            os.replace(tmp, dump)
            log('      已替换 dump（备份 .bak_%s）' % ts)
    log('DONE  异常 %d 项' % len(bad))
    for b in bad:
        log('   !! %s  %s' % b)
    return 0


if __name__ == '__main__':
    # 本脚本改 EDA 器件位置 + 重导 dump，全程持单写锁（E6/K90）
    with G.lock('xlayer-full'):
        raise SystemExit(main())
