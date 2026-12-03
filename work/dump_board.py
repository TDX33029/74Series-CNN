#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-capture one board's PCB dump from EDA (single writer, lock protected).

usage: dump_board.py <spec.json>
spec: {"key":..., "project":..., "pcb":..., "dump":"<path to overwrite>"}
Keeps the previous dump as <path>.bak_<timestamp> and reports how many pads
ended up narrower than 5 mil (the corruption signature seen on B05A-2).
"""
import json, os, shutil, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=600, retries=3):
    txt = ''
    for i in range(retries):
        w = live_win()
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        txt = r.stdout + ('\n' + r.stderr if r.stderr and r.stderr.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if r.returncode == 0:
            return 0, txt
        print('  retry', i + 1, txt.strip().splitlines()[-1][:110] if txt.strip() else '',
              flush=True)
        time.sleep(4)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def slivers(path):
    d = jl(path)
    n = tot = 0
    for c in d['components']:
        for q in c.get('pads') or []:
            tot += 1
            if min(q.get('width') or 999, q.get('height') or 999) < 5:
                n += 1
    return n, tot


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    proj, pcb, dump = spec['project'], spec['pcb'], spec['dump']
    ts = time.strftime('%Y%m%d_%H%M%S')
    tmp = dump + '.new'
    run(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
         '--skip-version-check'], timeout=300)
    rc, txt = run(['doc', 'open', pcb, '--project', proj], timeout=300)
    print('  doc open rc', rc, flush=True)
    rc, txt = run(['pcb', 'dump', '--project', proj, '--doc', pcb], out=tmp, timeout=1200)
    print('  dump rc', rc, flush=True)
    if rc != 0:
        print(txt[-300:], flush=True)
        return 1
    s_new, tot = slivers(tmp)
    s_old = slivers(dump)[0] if os.path.exists(dump) else -1
    print(f'  pads={tot} slivers old={s_old} new={s_new}', flush=True)
    if s_new:
        print('  FAIL: new dump still has sliver pads, not replacing', flush=True)
        return 2
    if os.path.exists(dump):
        shutil.copy2(dump, f'{dump}.bak_{ts}')
    os.replace(tmp, dump)
    print(f'  replaced {dump} (backup .bak_{ts})', flush=True)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='dump-board'):
        sys.exit(main())
