#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the power-pour loop over a list of boards, strictly one board at a time.

power_board.py already holds the EDA single-writer lock around every step, but
two of them running at once would interleave pours on different documents and
starve the editor, so serialisation belongs here (E6).  The verdict is read back
from the DRC that the tools wrote, never assumed.

usage: pourq_driver.py "B08A-4_FC1_PCB,B07A-2_POOL2_PCB" [--iters 3]
"""
import json, os, subprocess, sys, time

OUT = 'work/pourq'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def state(name):
    """(power-unconnected, clearance) from the newest DRC in work/pours/<board>."""
    d = os.path.join('work', 'pours', name)
    best = None
    if os.path.isdir(d):
        for f in os.listdir(d):
            if not f.startswith('drc'):
                continue
            p = os.path.join(d, f)
            if f == 'drc.json' or f.startswith(('drc_pwr_', 'drc_clean_')):
                if best is None or os.path.getmtime(p) > os.path.getmtime(best):
                    best = p
    if not best:
        return None, None
    try:
        d = jl(best)
    except Exception:
        return None, None
    rows = []
    for k in ('errors', 'result'):
        v = d.get(k)
        if isinstance(v, list):
            rows = v
        elif isinstance(v, dict):
            for vv in v.values():
                if isinstance(vv, list):
                    rows += vv
    if not rows:
        def walk(n):
            if isinstance(n, list):
                for x in n:
                    walk(x)
            elif isinstance(n, dict):
                if n.get('errorType'):
                    rows.append(n)
                for v in n.values():
                    walk(v)
        walk(d)
    unc = sum(1 for r in rows if 'onnection' in str(r.get('errorType', '')))
    clr = sum(1 for r in rows if 'learance' in str(r.get('errorType', '')))
    return unc, clr


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    names = [x.strip() for x in sys.argv[1].split(',') if x.strip()]
    iters = sys.argv[sys.argv.index('--iters') + 1] if '--iters' in sys.argv else '3'
    os.makedirs(OUT, exist_ok=True)
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'boards': []}
    for name in names:
        rec = {'board': name}
        t0 = time.time()
        log = os.path.join(OUT, name + '.log')
        with open(log, 'w', encoding='utf-8') as fh:
            subprocess.run([sys.executable, '-u', 'work/power_board.py', name,
                            '--iters', iters], stdout=fh, stderr=subprocess.STDOUT)
        unc, clr = state(name)
        rec.update(sec=round(time.time() - t0), unconnected=unc, clearance=clr,
                   verdict='CLEAN' if (clr == 0 and unc == 0) else
                           ('CLEARANCE-ERR' if clr else 'STRANDED'))
        rep['boards'].append(rec)
        print('%-22s %-14s unconnected=%s clearance=%s [%ds]'
              % (name, rec['verdict'], unc, clr, rec['sec']), flush=True)
        json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    print('pour queue done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
