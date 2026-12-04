#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Which boards' PCB copper no longer matches their final plan?

applied_ok.json markers were purged during the campaign, so the only trustworthy
check is the board itself: count the signal tracks on the PCB and compare with
the plan's signal lines.  A board that matches needs no re-apply.

usage: apply_check.py [--boards a,b] [--apply]
       --apply runs reconcile/chunk_apply3.py for every mismatch (one at a time)
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def boards():
    out = []
    for mp in ('work/campaign_manifest.json',
               '.work_b04r_all_20261202/manifest_route.json'):
        if os.path.exists(mp):
            out += json.load(open(mp, encoding='utf-8'))
    return out


def run(args, out=None, timeout=1800, retries=5):
    txt, rc = '', 1
    for i in range(retries):
        try:
            w = my_window()
        except Exception:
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


def ensure_ctx(proj, pcb, tries=8):
    for i in range(tries):
        rc, txt = run(['project', 'info'], timeout=120, retries=2)
        try:
            d, _ = json.JSONDecoder().raw_decode(txt[txt.find('{'):])
            if (d.get('context') or {}).get('projectUuid') == proj:
                return True
        except Exception:
            pass
        run(['project', 'open', '--project-uuid', proj,
             '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
        run(['doc', 'open', pcb, '--project', proj], timeout=600)
        time.sleep(3)
    return False


def main():
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    do_apply = '--apply' in sys.argv
    os.makedirs('work/applycheck', exist_ok=True)
    rows = []
    with eda_lock(timeout=7200, tag='chk'):
        for b in boards():
            name = b['pcb_name']
            if only and name not in only:
                continue
            pf = os.path.join(b['outdir'], 'plan_final.json')
            if not os.path.exists(pf):
                continue
            plan = jl(pf)
            want = sum(1 for e in plan if e['net'] not in POWER
                       for _ in (e.get('lines') or []))
            proj, pcb = b['project_uuid'], b['pcb']
            out = os.path.join('work', 'applycheck', name + '.tracks.json')
            if not ensure_ctx(proj, pcb):
                rows.append((name, want, None, 'ctx-lost'))
                continue
            rc, txt = run(['pcb', 'track-list'] + ['--project', proj, '--doc', pcb],
                          out=out, timeout=1200)
            have = None
            try:
                d = jl(out)
                have = sum(1 for t in d['result']['lines']
                           if (t.get('net') or '') not in POWER)
            except Exception:
                pass
            status = 'ok' if (have is not None and abs(have - want) <= 3) else 'MISMATCH'
            rows.append((name, want, have, status))
            print(f'{name:24s} plan={want:5d} board={have} {status}', flush=True)
    json.dump(rows, open('work/applycheck/summary.json', 'w', encoding='utf-8'), indent=1)
    bad = [r for r in rows if r[3] != 'ok']
    print(f'\n{len(rows)} boards, {len(bad)} need re-apply: {[r[0] for r in bad]}')
    if do_apply and bad:
        print('re-apply with reconcile/chunk_apply3.py (serial):')
        for r in bad:
            print('  easyeda/apply', r[0])


if __name__ == '__main__':
    main()
