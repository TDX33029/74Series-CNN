#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bind/replace net labels on connector pins (doc 2026-12-03, B10A-1/2/3).

For each (designator, pin, net): disconnect whatever label sits on the pin,
then connect a fresh net_label with the target net. Saves the page with
`schematic.save` and verifies the result from the page's connectivity IR.

usage: step2_bind_nets.py <spec.json> <outdir>
spec: {"project":"<uuid>","page":"<uuid>","board":"B10A-2",
       "pins":[["J3","50","RESET_N"],...]}
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
sys.path.insert(0, os.path.join(BASE, 'rework'))
from sch_conn import get as sch_get          # noqa: E402


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=600, win=None):
    """Run one CLI call; retry once with a fresh window id on a connector miss."""
    for attempt in (0, 1):
        a = args + (['--window', win] if win else [])
        t0 = time.time()
        try:
            r = subprocess.run(['easyeda'] + a, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se and se.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if rc == 0:
            return rc, txt, time.time() - t0
        if attempt == 0 and ('did not respond' in txt or 'retired context' in txt
                             or 'STALE_WINDOW' in txt or 'no connected window' in txt):
            win = live_win()
            print(f'    (retry with window {win})', flush=True)
            time.sleep(2)
            continue
        return rc, txt, time.time() - t0


def pinmap(d):
    netname = {n['id']: n['name'] for n in d['nets']}
    byc = {c['ref']: c['id'] for c in d['components']}
    out = {}
    for c in d['connections']:
        ref = next((r for r, i in byc.items() if i == c['componentId']), c['componentId'])
        out[(ref, str(c['pinNumber']))] = netname.get(c.get('netId'))
    return out


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    proj, page, board = spec['project'], spec['page'], spec['board']
    win = live_win()
    common = ['--project', proj, '--doc', page]
    print(f'=== {board} page={page} pins={len(spec["pins"])} window={win}', flush=True)
    run(['doc', 'open', page, '--project', proj], timeout=300, win=win)
    before = pinmap(sch_get(proj, page, live_win()))
    json.dump({f'{k[0]}.{k[1]}': v for k, v in sorted(before.items())},
              open(os.path.join(outdir, f'{board}_pins_before.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)

    for des, pin, net in spec['pins']:
        cur = before.get((des, pin))
        if cur == net:
            print(f'  {des}.{pin} already {net}', flush=True)
            continue
        win = live_win()
        rc, so, dt = run(['sch', 'disconnect', '--pin', f'{des}:{pin}'] + common,
                         out=os.path.join(outdir, f'{board}_{des}{pin}_disc.txt'),
                         win=win)
        print(f'  {des}.{pin} disconnect (was {cur}) rc={rc} {dt:.0f}s', flush=True)
        win = live_win()
        rc, so, dt = run(['sch', 'connect', '--pin', f'{des}:{pin}', '--kind', 'net_label',
                          '--net', net] + common,
                         out=os.path.join(outdir, f'{board}_{des}{pin}_conn.txt'), win=win)
        print(f'  {des}.{pin} connect {net} rc={rc} {dt:.0f}s', flush=True)
        if rc != 0:
            print('    tail:', so[-180:].replace('\n', ' '), flush=True)

    win = live_win()
    rc, so, dt = run(['call', 'schematic.save', '--project', proj, '--doc', page],
                     out=os.path.join(outdir, f'{board}_save.txt'), win=win)
    print(f'  schematic.save rc={rc} {dt:.0f}s', flush=True)
    after = pinmap(sch_get(proj, page, live_win()))
    json.dump({f'{k[0]}.{k[1]}': v for k, v in sorted(after.items())},
              open(os.path.join(outdir, f'{board}_pins_after.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = True
    for des, pin, net in spec['pins']:
        got = after.get((des, pin))
        good = got == net
        ok &= good
        print(f'  VERIFY {des}.{pin} = {got} (want {net}) {"OK" if good else "FAIL"}', flush=True)
    print('  RESULT', 'PASS' if ok else 'FAIL', flush=True)
    return 0 if ok else 2


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='rework-nets'):
        sys.exit(main())
