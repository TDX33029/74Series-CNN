#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Write one board's plan with plain `pcb plan-apply`, net-chunk by net-chunk.

apply_queue drives work/move_block_apply.py, which expects the "move the IC
block" workflow and dies half way on these boards.  This applier does only what
the write needs:

  open project/doc -> rip-up all -> save/reload -> plan-apply in N-net chunks
  (save + reload between chunks) -> save/reload -> pour-rebuild -> DRC

usage: apply_simple.py <board> [--chunk 20] [--dry]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def load_board(name):
    for mp in ('work/campaign_manifest.json',
               '.work_b04r_all_20261202/manifest_route.json'):
        try:
            man = json.load(open(mp, encoding='utf-8'))
        except Exception:
            continue
        for b in man:
            if b['pcb_name'] == name:
                return b
    raise SystemExit('board not found: ' + name)


def run(args, out=None, timeout=1800, retries=4):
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
    name = sys.argv[1]
    chunk = int(sys.argv[sys.argv.index('--chunk') + 1]) if '--chunk' in sys.argv else 20
    dry = '--dry' in sys.argv
    b = load_board(name)
    proj, pcb = b['project_uuid'], b['pcb']
    outdir = os.path.join(b['outdir'], 'apply_simple')
    os.makedirs(outdir, exist_ok=True)
    plan = [e for e in jl(os.path.join(b['outdir'], 'plan_final.json'))
            if e.get('lines') and e['net'] not in POWER]
    print(f'{name}: {len(plan)} nets, {sum(len(e["lines"]) for e in plan)} lines',
          flush=True)
    if dry:
        return 0
    common = ['--project', proj, '--doc', pcb]
    t0 = time.time()
    with eda_lock(timeout=7200, tag='apply'):
        if not ensure_ctx(proj, pcb):
            print('  CTX LOST', flush=True)
            return 1
        run(['pcb', 'rip-up'] + common, timeout=1800)
        run(['pcb', 'save'] + common)
        run(['doc', 'reload'] + common, timeout=900)
        for i in range(0, len(plan), chunk):
            part = plan[i:i + chunk]
            cp = os.path.join(outdir, f'chunk_{i // chunk:02d}.json')
            json.dump(part, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
            rc, txt = run(['pcb', 'plan-apply', '--plan', cp, '--project-uuid', proj,
                           '--layer-map', LAP, '--passes', '2'] + common,
                          out=cp + '.out', timeout=3600)
            print(f'  chunk {i // chunk} ({len(part)} nets) rc={rc} '
                  f'[{time.time() - t0:.0f}s]', flush=True)
            if rc:
                print('   ', (txt.strip().splitlines() or [''])[-1][:120], flush=True)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
        run(['pcb', 'pour-rebuild'] + common, timeout=2400)
        run(['pcb', 'save'] + common)
        run(['doc', 'reload'] + common, timeout=900)
        rc, txt = run(['pcb', 'track-list'] + common,
                      out=os.path.join(outdir, 'tracks.json'), timeout=1200)
        have = None
        try:
            have = sum(1 for t in jl(os.path.join(outdir, 'tracks.json'))['result']['lines']
                       if (t.get('net') or '') not in POWER)
        except Exception:
            pass
        dpath = os.path.join(outdir, 'drc.json')
        run(['pcb', 'drc'] + common, out=dpath, timeout=3600)
        summary = {}
        try:
            d = jl(dpath)
            rows = []

            def w(n):
                if isinstance(n, list):
                    for x in n:
                        w(x)
                elif isinstance(n, dict):
                    if n.get('errorType'):
                        rows.append(n)
                    for v in n.values():
                        w(v)
            w(d.get('result') or {})
            for r in rows:
                summary[r['errorType']] = summary.get(r['errorType'], 0) + 1
        except Exception:
            pass
        want = sum(len(e['lines']) for e in plan)
        print(f'{name}: wrote tracks={have}/{want} drc={summary} '
              f'[{time.time() - t0:.0f}s]', flush=True)
        if have is not None and abs(have - want) <= 3 and not summary.get('Clearance Error'):
            json.dump(dict(nets=len(plan), lines=want, tracks=have, drc=summary,
                           at=time.strftime('%Y-%m-%d %H:%M:%S')),
                      open(os.path.join(b['outdir'], 'applied_ok.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
