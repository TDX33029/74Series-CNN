#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One EDA actor, many boards: verify -> write -> real-DRC cleanup -> pour.

Running separate drivers in parallel made the editor hand over between tasks
while the previous `pour-rebuild` was still recomputing, so the next task's
`project info` timed out and the board was skipped ("CTX LOST").  This script
does the whole per-board chain in ONE process so the editor is never asked to
start the next step before it has settled.

Per board:
  1. verify_plan          (offline)  -- refuse plans with clearance errors
  2. apply_safe.py        (write)    -- rip-up + 15-net chunks + save + DRC
  3. auto_clear.py        (judge)    -- only if the write left clearance errors
  4. power_board.py       (pour)     -- optional, --pour boards

usage: finalize_boards.py --write "A,B" [--pour "C,D"] [--min-rate 0.95]
"""
import json, os, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
OUT = 'work/finalize'
POWER = ('GND', '+5V', '+VLED')
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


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


def audit_plan(b, name):
    pf = os.path.join(b['outdir'], 'plan_final.json')
    vp = os.path.join(OUT, name + '.verify.json')
    subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', pf,
                    '--out', vp], capture_output=True, timeout=7200)
    v, pl = jl(vp), jl(pf)
    errs = v.get('errors') or []
    nets = [e for e in pl if e['net'] not in POWER]
    func = [e['net'] for e in nets if not e['net'].startswith('SPARE')]
    fail = {e['net'] for e in nets if e.get('failed') or not e.get('lines')}
    okf = len([n for n in func if n not in fail])
    return dict(errors=len(errs), func=len(func), func_ok=okf,
                rate=round(okf / max(1, len(func)), 4), failed=len(fail))


def write_board(name, b, min_rate):
    rec = {'board': name, 'phase': 'write'}
    a = audit_plan(b, name)
    rec.update(a)
    print('--- %s: %d segs ok, %d clearance errors, functional %d/%d = %.1f%%'
          % (name, 0, a['errors'], a['func_ok'], a['func'], 100 * a['rate']), flush=True)
    if a['errors']:
        rec['result'] = 'skipped-clearance'
        return rec
    if a['rate'] < min_rate:
        rec['result'] = 'skipped-rate'
        return rec
    t0 = time.time()
    r = subprocess.run([sys.executable, '-u', 'work/apply_safe.py', name],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=8 * 3600)
    log = os.path.join(OUT, name + '.apply.log')
    open(log, 'w', encoding='utf-8').write((r.stdout or '') + (r.stderr or ''))
    rec['apply_rc'] = r.returncode
    rec['sec'] = round(time.time() - t0)
    rep = os.path.join(b['outdir'], 'apply_safe', 'report.json')
    try:
        d = jl(rep)
        rec['tracks'] = d.get('tracks')
        rec['drc'] = d.get('drc')
        rec['dropped'] = d.get('dropped') or []
    except Exception:
        pass
    rec['result'] = 'written' if r.returncode == 0 else 'written-with-issues'
    # The offline plan and the editor disagree by ~0.5 mil on pad clearance
    # (K63), so the last word belongs to the real DRC: clean up what it condemns.
    if (rec.get('drc') or {}).get('Clearance Error'):
        t1 = time.time()
        c = subprocess.run([sys.executable, '-u', 'work/auto_clear.py', name, '--rounds', '2'],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=6 * 3600)
        open(os.path.join(OUT, name + '.clean.log'), 'w', encoding='utf-8').write(
            (c.stdout or '') + (c.stderr or ''))
        rec['clean_rc'] = c.returncode
        rec['clean_sec'] = round(time.time() - t1)
        rec['result'] = 'written+cleaned' if c.returncode == 0 else 'written+clean-failed'
    return rec


def pour_board(name, b, iters='3'):
    rec = {'board': name, 'phase': 'pour'}
    t0 = time.time()
    log = os.path.join(OUT, name + '.pour.log')
    with open(log, 'w', encoding='utf-8') as fh:
        subprocess.run([sys.executable, '-u', 'work/power_board.py', name,
                        '--iters', iters], stdout=fh, stderr=subprocess.STDOUT)
    rec['sec'] = round(time.time() - t0)
    try:
        import pourq_driver as PQ
        unc, clr = PQ.state(name)
        rec.update(unconnected=unc, clearance=clr,
                   result='CLEAN' if (clr == 0 and unc == 0) else
                          ('CLEARANCE-ERR' if clr else 'STRANDED'))
    except Exception as e:
        rec['result'] = 'pour-error: %s' % e
    print('--- %s pour: %s' % (name, rec), flush=True)
    return rec


def main():
    os.makedirs(OUT, exist_ok=True)
    wr = [x.strip() for x in sys.argv[sys.argv.index('--write') + 1].split(',')
          if x.strip()] if '--write' in sys.argv else []
    pr = [x.strip() for x in sys.argv[sys.argv.index('--pour') + 1].split(',')
          if x.strip()] if '--pour' in sys.argv else []
    min_rate = float(sys.argv[sys.argv.index('--min-rate') + 1]) \
        if '--min-rate' in sys.argv else 0.95
    man = boards()
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'min_rate': min_rate,
           'boards': []}
    path = os.path.join(OUT, 'report.json')
    for name in wr:
        if name not in man:
            print('%s: unknown' % name, flush=True)
            continue
        rec = write_board(name, man[name], min_rate)
        rep['boards'].append(rec)
        json.dump(rep, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for name in pr:
        if name not in man:
            continue
        rec = pour_board(name, man[name])
        rep['boards'].append(rec)
        json.dump(rep, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
