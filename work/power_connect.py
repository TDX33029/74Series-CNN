#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make every power pad reach its plane: fanout stubs -> write -> re-pour -> DRC.

Steps per board (single writer, my window only):
  1. offline fanout plan from the last DRC (work/power_fanout.py output)
  2. rip-up the three power nets (tracks/vias only; pours are untouched)
  3. save + doc reload   (the engine is stale right after a mutation, K52)
  4. plan-apply the fanout plan
  5. save + reload, pour-rebuild, save
  6. DRC -> count unconnected power pads; iterate while it improves

usage: power_connect.py <board_name> [--rounds 3] [--timeout S]
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def load_board(name):
    for mp in ('work/campaign_manifest.json',
               '.work_b04r_all_20261202/manifest_route.json'):
        man = json.load(open(mp, encoding='utf-8'))
        for b in man:
            if b['pcb_name'] == name:
                return b
    raise SystemExit('board not found')


def run(args, out=None, timeout=1800, retries=5):
    txt = ''
    for i in range(retries):
        try:
            w = my_window()
        except Exception as e:
            time.sleep(8)
            continue
        try:
            r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', env=ENV,
                               timeout=timeout)
            rc, txt = r.returncode, (r.stdout or '') + (r.stderr or '')
        except subprocess.TimeoutExpired as e:
            rc, txt = 124, (e.stdout or '') + 'TIMEOUT'
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if rc == 0:
            return rc, txt
        time.sleep(4)
    return rc, txt


def drc_by_net(path):
    d = jl(path)
    rows = []

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if n.get('errorType'):
                rows.append(n)
            for v in n.values():
                walk(v)
    walk(d.get('result') or {})
    c = collections.Counter()
    for r in rows:
        c[(r['errorType'], r.get('net'))] += 1
    return c, rows


def main():
    name = sys.argv[1]
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 3
    b = load_board(name)
    proj, pcb = b['project_uuid'], b['pcb']
    outdir = os.path.join('work', 'pours', name)
    os.makedirs(outdir, exist_ok=True)
    common = ['--project', proj, '--doc', pcb]
    with eda_lock(timeout=7200, tag='power'):
        for rnd in range(rounds):
            print(f'=== {name} round {rnd}', flush=True)
            rc, _ = run(['project', 'open', '--project-uuid', proj,
                         '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
            rc, _ = run(['doc', 'open', pcb, '--project', proj], timeout=600)
            print('  open rc', rc, flush=True)
            # 1) compute the fanout from the last DRC
            subprocess.run([sys.executable, 'work/power_fanout.py', name],
                           capture_output=True, timeout=3600)
            fp = os.path.join('work', 'fanout', name, 'plan_fanout.json')
            if not os.path.exists(fp):
                print('  no fanout plan', flush=True)
                return 1
            plan = jl(fp)
            if not plan:
                print('  fanout plan empty -> nothing to write', flush=True)
                break
            # 2) clear the power nets' own copper so plan-apply can own them
            for net in ('GND', '+5V', '+VLED'):
                run(['pcb', 'rip-up', '--net', net] + common, timeout=900)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            # 3) write the stubs
            rc, txt = run(['pcb', 'plan-apply', '--plan', fp, '--project-uuid', proj,
                           '--layer-map', LAP] + common,
                          out=os.path.join(outdir, f'fanout_apply_{rnd}.txt'))
            print('  plan-apply rc', rc, flush=True)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            # 4) re-pour and check
            run(['pcb', 'pour-rebuild'] + common, timeout=1800)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            dpath = os.path.join(outdir, 'drc.json')
            run(['pcb', 'drc'] + common, out=dpath, timeout=2400)
            c, rows = drc_by_net(dpath)
            power = {k: v for k, v in c.items()
                     if k[0] == 'Connection Error' and k[1] in ('GND', '+5V', '+VLED')}
            clear = {k: v for k, v in c.items() if k[0] == 'Clearance Error'}
            print(f'  drc: power-unconnected={sum(power.values())} {power} '
                  f'clearance={sum(clear.values())}', flush=True)
            if sum(clear.values()) > 0:
                print('  clearance errors present:', clear, flush=True)
            if not power:
                break
    return 0


if __name__ == '__main__':
    sys.exit(main())
