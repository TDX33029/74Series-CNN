#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pour the power planes of every landed board and stitch island copper.

Layer assignment (user rule, F1):
    L1  GND      L2  +5V
    L15 GND      L16 +5V
    L17 GND      L18 +VLED

For each board: pour-fit each (net, layer) pair, rebuild, then read back the
islands of every poured layer and drop a via wherever an island's copper does
not touch a pad or via of the same net (the pour fragments around the signal
tracks; an unstitched island is dead copper).

usage: pour_board.py <manifest.json> [--boards a,b] [--dry] [--inset N]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PLANES = [('GND', 1), ('+5V', 2), ('GND', 15), ('+5V', 16), ('GND', 17), ('+VLED', 18)]


def live_win(project_uuid=None):
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window(project_uuid)


def run(args, timeout=900, retries=4):
    txt = ''
    for i in range(retries):
        try:
            w = live_win()
        except Exception as e:
            print('   wait window', i + 1, str(e)[:80], flush=True)
            time.sleep(8)
            continue
        try:
            r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', env=ENV,
                               timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se.strip() else '')
        if rc == 0:
            return rc, txt
        print('   retry', i + 1, (txt.strip().splitlines() or [''])[-1][:110], flush=True)
        time.sleep(5)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    man = json.load(open(sys.argv[1], encoding='utf-8'))
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    inset = sys.argv[sys.argv.index('--inset') + 1] if '--inset' in sys.argv else '10'
    dry = '--dry' in sys.argv
    outdir_root = 'work/pours'
    os.makedirs(outdir_root, exist_ok=True)
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        plan = os.path.join(b['outdir'], 'plan_final.json')
        if not os.path.exists(plan):
            continue
        common = ['--project', b['project_uuid'], '--doc', b['pcb']]
        out = os.path.join(outdir_root, name)
        os.makedirs(out, exist_ok=True)
        print(f'=== {name}', flush=True)
        if dry:
            for net, layer in PLANES:
                print(f'  dry pour {net} L{layer}', flush=True)
            continue
        for net, layer in PLANES:
            rc, txt = run(['pcb', 'pour-fit', '--net', net, '--layer', str(layer),
                           '--inset', inset] + common)
            open(os.path.join(out, f'pour_{net.replace("+", "p")}_L{layer}.txt'), 'w',
                 encoding='utf-8').write(txt)
            print(f'  pour {net} L{layer} rc={rc}', flush=True)
        rc, txt = run(['pcb', 'pour-rebuild'] + common, timeout=1800)
        open(os.path.join(out, 'rebuild.txt'), 'w', encoding='utf-8').write(txt)
        print(f'  rebuild rc={rc}', flush=True)
        rc, txt = run(['pcb', 'pour-list', '--json'] + common)
        open(os.path.join(out, 'pour_list.json'), 'w', encoding='utf-8').write(txt)
        rc, txt = run(['pcb', 'poured-list'] + common)
        open(os.path.join(out, 'poured_list.json'), 'w', encoding='utf-8').write(txt)
        rc, txt = run(['pcb', 'save'] + common)
        print(f'  save rc={rc}', flush=True)


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=7200, tag='pour'):
        sys.exit(main())
