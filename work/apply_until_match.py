#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply plans until every PCB's copper matches its plan.

The routing campaign kept improving plans after some were already written, and
several boards had no copper at all.  This driver loops:

  apply_check (read-only)  ->  filtered manifest of mismatches  ->  apply_queue
  ... until nothing is left to write (or a round makes no progress)

Only boards whose plan verifies with 0 clearance errors are handed to the
writer; a board that fails verification is reported and left alone.

usage: apply_until_match.py [--rounds 4]
"""
import json, os, subprocess, sys, time

MANIFESTS = ('work/campaign_manifest.json', '.work_b04r_all_20261202/manifest_route.json')
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def boards():
    out = []
    for mp in MANIFESTS:
        if os.path.exists(mp):
            out += json.load(open(mp, encoding='utf-8'))
    return out


def check(names=None):
    """{board: (plan, board_count, status)} from apply_check."""
    cmd = [sys.executable, 'work/apply_check.py']
    if names:
        cmd += ['--boards', ','.join(names)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace')
    st = {}
    for line in (p.stdout or '').splitlines():
        f = line.split()
        if len(f) >= 4 and f[1].startswith('plan='):
            try:
                plan = int(f[1].split('=')[1])
            except Exception:
                continue
            board = f[2].split('=')[1]
            st[f[0]] = (plan, board, f[3])
    return st


def main():
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 4
    man = boards()
    byname = {b['pcb_name']: b for b in man}
    for rnd in range(rounds):
        print(f'=== round {rnd} {time.strftime("%H:%M")}', flush=True)
        st = check()
        bad = [n for n, v in st.items() if v[2] != 'ok']
        print(f'  {len(st)} checked, {len(bad)} mismatch', flush=True)
        if not bad:
            break
        ready = []
        for n in bad:
            b = byname.get(n)
            if not b:
                continue
            if os.path.exists(os.path.join(b['outdir'], 'applied_ok.json')):
                os.remove(os.path.join(b['outdir'], 'applied_ok.json'))
            vf = os.path.join(b['outdir'], 'plan_final_verify.json')
            try:
                errs = len(jl(vf).get('errors') or [])
            except Exception:
                errs = None
            if errs == 0:
                ready.append(b)
            else:
                print(f'  {n}: verify errors {errs} -> not applied', flush=True)
        if not ready:
            print('  nothing writeable', flush=True)
            break
        mp = 'work/manifest_apply_round%d.json' % rnd
        json.dump(ready, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'  writing {len(ready)} boards: {[b["pcb_name"] for b in ready]}', flush=True)
        subprocess.run([sys.executable, '-u', 'work/apply_queue.py', mp],
                       timeout=8 * 3600)
    st = check()
    bad = [n for n, v in st.items() if v[2] != 'ok']
    print(f'final: {len(st) - len(bad)}/{len(st)} boards match, still off: {bad}', flush=True)


if __name__ == '__main__':
    main()
