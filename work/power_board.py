#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Drive one board's power planes to 0 clearance errors and 0 stranded pads.

Loop (each step is a separate EDA session, all under the single-writer lock):

  1. power_write --rounds 1     rip the power nets, pour, stub every stranded
                                pad, stitch dead islands
  2. power_clean --rounds 2     delete exactly the primitives DRC condemns
  3. power_write --topup        re-place the pads that are still stranded,
                                never reusing a spot DRC already rejected
  4. power_clean --rounds 2     clean again
  5. repeat 3+4 while the stranded count improves

usage: power_board.py <board> [--iters 3]
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def state(name):
    """(power-unconnected, clearance) from the newest DRC the tools wrote."""
    d = os.path.join('work', 'pours', name)
    best = None
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.startswith('drc'):
            continue
        p = os.path.join(d, f)
        if f == 'drc.json' or f.startswith('drc_pwr_') or f.startswith('drc_clean_'):
            if best is None or os.path.getmtime(p) > os.path.getmtime(best):
                best = p
    if not best:
        return None, None
    try:
        s = open(best, encoding='utf-8').read()
        doc, _ = json.JSONDecoder().raw_decode(s.lstrip())
    except Exception:
        return None, None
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
    walk(doc.get('result') or {})
    pw = sum(1 for r in rows if r['errorType'] == 'Connection Error'
             and (r.get('net') or '') in ('GND', '+5V', '+VLED'))
    cl = sum(1 for r in rows if r['errorType'] == 'Clearance Error')
    return pw, cl


def run(script, *args):
    t0 = time.time()
    d = os.path.join('work', 'pours', args[0])
    os.makedirs(d, exist_ok=True)
    log = os.path.join(d, os.path.basename(script) + '.loop.log')
    with open(log, 'a', encoding='utf-8') as fh:
        fh.write(f'\n### {time.strftime("%H:%M:%S")} {script} {" ".join(args)}\n')
        fh.flush()
        rc = subprocess.run([sys.executable, '-u', os.path.join('work', script)] +
                            list(args), stdout=fh, stderr=subprocess.STDOUT).returncode
    return rc, time.time() - t0


def main():
    name = sys.argv[1]
    iters = int(sys.argv[sys.argv.index('--iters') + 1]) if '--iters' in sys.argv else 3
    print(f'== {name}', flush=True)
    rc, dt = run('power_write.py', name, '--rounds', '1')
    rc, dt = run('power_clean.py', name, '--rounds', '2')
    pw, cl = state(name)
    print(f'  after write+clean: stranded={pw} clearance={cl} ({dt:.0f}s)', flush=True)
    prev = pw if pw is not None else 10 ** 9
    for it in range(iters):
        if pw == 0 and cl == 0:
            break
        rc, dt = run('power_write.py', name, '--topup', '--rounds', '1')
        rc, dt = run('power_clean.py', name, '--rounds', '2')
        pw, cl = state(name)
        print(f'  iter {it}: stranded={pw} clearance={cl} ({dt:.0f}s)', flush=True)
        if pw is not None and pw >= prev:
            break
        prev = pw
    print(f'== {name} FINAL stranded={pw} clearance={cl}', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
