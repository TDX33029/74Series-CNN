#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只应用「计划里的这几个网」，不碰板上其它铜。

`plan-apply` 只重写计划中列出的网，所以：
  1. 先 `pcb rip-up --net <n>` 把这几个网的旧铜清掉（K56：不清会重叠）
  2. 再按 ≤6 网一块 `plan-apply`（K103：15 网会周期性把 daemon 写死）
  3. 每块只 `pcb save`，收尾统一 `doc reload`（K85）

usage: apply_nets.py <board> <plan.json> [--chunk 4] [--dry]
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
import groups as G                                     # noqa: E402
import power_finish as P0                              # noqa: E402
from edalock import eda_lock                           # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def main():
    a = sys.argv[1:]
    board, plan = a[0], a[1]
    chunk = 4
    if '--chunk' in a:
        chunk = int(a[a.index('--chunk') + 1])
    if '_b' in board:
        g, no = board.rsplit('_b', 1)
        proj, pcb = G.proj_of(g), G.docs(g)[int(no)]['pcb']
    else:
        proj, pcb = P0.resolve(board)
    win = window()
    if not win:
        log('!! 无窗口')
        return 2
    ents = json.load(open(plan, encoding='utf-8'))
    if '--only' in a:                      # 只写这些网，其余铜保持不动
        only = set(json.load(open(a[a.index('--only') + 1], encoding='utf-8')))
        ents = [e for e in ents if e['net'] in only]
    ents = [e for e in ents if not e.get('failed') and (e.get('lines') or e.get('vias'))]
    log('%s 待写 %d 网 / %d 段 / %d 孔'
        % (board, len(ents), sum(len(e.get('lines') or []) for e in ents),
           sum(len(e.get('vias') or []) for e in ents)))
    base = ['--doc', pcb, '--project-uuid', proj, '--window', win]
    common = ['--doc', pcb, '--project', proj, '--window', win]
    with eda_lock(timeout=14400, tag='apply-nets'):
        call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
              '--skip-version-check', '--window', win], 900)
        time.sleep(2)
        if not P0.open_doc_api(pcb, win):
            log('!! 打开文档失败，中止写板（旧铜未清，禁止继续）')
            return 3
        # 先清旧铜（rip-up 只认 --project，不认 --project-uuid，实测 K-new）
        # 2026-12-09 实测：rip-up 超时被旧代码只打日志继续 plan-apply，
        # 旧铜未清会与新铜重叠（K56），故任一撕线失败必须中止整板。
        for e in ents:
            rc, so = call(['pcb', 'rip-up', '--net', e['net']] + common, 900)
            if rc != 0:
                log('  rip-up %s rc=%s %s' % (e['net'], rc, so[-80:].replace('\n', ' ')))
                log('!! rip-up 失败，中止写板（禁止带旧铜 plan-apply）')
                return 3
        call(['pcb', 'save'] + common, 900)
        if not P0.open_doc_api(pcb, win):
            log('!! save 后打开文档失败，中止写板')
            return 3
        for i in range(0, len(ents), chunk):
            sub = ents[i:i + chunk]
            fp = os.path.join(os.path.dirname(plan), 'apply_c%02d.json' % (i // chunk))
            json.dump(sub, open(fp, 'w', encoding='utf-8'), ensure_ascii=False)
            rc, so = call(['pcb', 'plan-apply', '--plan', fp, '--layer-map', LAP,
                           '--passes', '2'] + base, 3600)
            open(fp + '.txt', 'w', encoding='utf-8').write(so)
            log('  chunk %d（%d 网）rc=%s %s'
                % (i // chunk, len(sub), rc, (so or '')[-120:].replace('\n', ' ')))
            call(['pcb', 'save'] + common, 900)
        if not P0.open_doc_api(pcb, win):
            log('!! 写后打开文档失败（铜已部分落盘，靠后续原生 DRC 复核，不重写）')
            return 3
        rc, so = call(['pcb', 'drc', '--json'] + common, 2400)
        d = jl(so) or {}
        log('  DRC counts: %s' % json.dumps(d.get('counts') or {}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
