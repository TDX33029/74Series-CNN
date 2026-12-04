#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serial write queue: verify each plan, then hand the clean ones to apply_safe.

Why a queue: the EDA single-writer rule (E6) means one board at a time, and the
routing jobs run for 30-60 min each.  Watching them by hand just leaves the
editor idle.  This driver

  * re-verifies every plan right before writing it -- a plan can be repaired
    while it waits in the queue, so a stale verdict must never decide a write
  * skips any plan with clearance errors instead of writing broken copper
  * skips plans below the functional success bar (the user's 95%)
  * runs apply_safe.py as a subprocess so per-board logging/rules stay in one
    place, and records the track count / DRC that apply_safe actually measured

usage: applyq_driver.py "B07A-2_POOL2_PCB,B04R_CONV1-5_PCB" [--min-rate 0.95]
"""
import json, os, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')
OUT = 'work/applyq'
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def boards():
    out = {}
    for mp in MANIFESTS:
        try:
            for b in json.load(open(mp, encoding='utf-8')):
                out[b['pcb_name']] = b
        except Exception:
            pass
    return out


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    names = [x.strip() for x in sys.argv[1].split(',') if x.strip()]
    min_rate = 0.95
    if '--min-rate' in sys.argv:
        min_rate = float(sys.argv[sys.argv.index('--min-rate') + 1])
    os.makedirs(OUT, exist_ok=True)
    man = boards()
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'),
           'min_rate': min_rate, 'boards': []}
    for name in names:
        b = man.get(name)
        rec = {'board': name}
        rep['boards'].append(rec)
        if not b:
            rec['result'] = 'unknown-board'
            print('%s: unknown board' % name, flush=True)
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        vp = os.path.join(OUT, name + '.verify.json')
        print('--- %s: verifying plan' % name, flush=True)
        subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', pf,
                        '--out', vp], capture_output=True, timeout=7200)
        try:
            v = jl(vp)
            pl = jl(pf)
        except Exception:
            rec['result'] = 'verify-failed'
            print('   verify output unreadable', flush=True)
            continue
        errs = v.get('errors') or []
        nets = [e for e in pl if e['net'] not in POWER]
        func = [e['net'] for e in nets if not e['net'].startswith('SPARE')]
        fail = {e['net'] for e in nets if e.get('failed') or not e.get('lines')}
        okf = len([n for n in func if n not in fail])
        rate = okf / max(1, len(func))
        rec.update(errors=len(errs), func=len(func), func_ok=okf, rate=round(rate, 4),
                   failed=len(fail))
        print('   plan: %d segs, %d clearance errors, functional %d/%d = %.1f%%'
              % (v.get('total_segments') or 0, len(errs), okf, len(func), 100 * rate),
              flush=True)
        if errs:
            rec['result'] = 'skipped-clearance'
            print('   SKIP: plan has clearance errors (repair first)', flush=True)
            continue
        if rate < min_rate:
            rec['result'] = 'skipped-rate'
            print('   SKIP: %.1f%% < %.1f%% -- reroute first'
                  % (100 * rate, 100 * min_rate), flush=True)
            continue
        t0 = time.time()
        r = subprocess.run([sys.executable, '-u', 'work/apply_safe.py', name],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=6 * 3600)
        log = os.path.join(OUT, name + '.apply.log')
        open(log, 'w', encoding='utf-8').write((r.stdout or '') + (r.stderr or ''))
        tail = [x for x in (r.stdout or '').strip().splitlines() if 'tracks=' in x]
        rec.update(result='applied' if r.returncode == 0 else 'apply-failed',
                   apply_rc=r.returncode, sec=round(time.time() - t0), log=log,
                   summary=tail[-1] if tail else '')
        print('   %s rc=%d: %s' % (rec['result'], r.returncode,
                                   rec['summary'] or (r.stdout or '')[-200:]), flush=True)
        json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('queue done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
