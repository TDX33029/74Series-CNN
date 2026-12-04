#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P3: move J2 of the four active end boards from the bottom edge (L1) to the
top edge (L2), the position the corrected end-board rule requires:

    J2 bbox centre = (1968, 3052.762), layer 2

Why: the plan used to put the last board's J2 on the bottom edge, where it can
never meet the previous board's J4 (bottom, L2) under the seam offset.  All
their nets are SPARE_xx, so nothing is re-routed -- but the geometry has to be
right, otherwise a re-land from the corrected plan would silently come back.

usage: p3_j2.py [--dry]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = 'work/p1p2'
TARGET = (1968.0, 3052.762)
TARGET_LAYER = 2

BOARDS = [('B05A_POOL1', '2a6c04d9a5634c1a9af943051daac1b3', '52c5ea1d2944005e', 'B05A-4_POOL1'),
          ('B07A_POOL2', '78a055e2e4a14292a593ca57aec5a066', '4d39c4ef9968827d', 'B07A-4_POOL2'),
          ('B08A_FC1', '197637d5cdfa4d5cbfd230d61ead03b7', '16816a6a9c17a4f6', 'B08A-12_FC1'),
          ('B10A_ARGMAX', '5e8116b7091c4a7cbbeb685238d0ff3b', 'fbada961df0d56a6', 'B10A-4_ARGMAX')]


def jl(txt):
    i = txt.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[i:])[0]
    except Exception:
        return None


def run(args, tag='', timeout=1200, retries=3):
    last = ''
    for _ in range(retries):
        try:
            w = my_window()
        except Exception:
            time.sleep(6)
            continue
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        last = (r.stdout or '') + (r.stderr or '')
        if tag:
            open(os.path.join(OUT, tag + '.txt'), 'w', encoding='utf-8').write(last)
        if r.returncode == 0 and jl(last) and jl(last).get('ok', True):
            return jl(last)
        time.sleep(5)
    return jl(last)


def ensure_ctx(proj, pcb, tries=6):
    for _ in range(tries):
        d = run(['project', 'info'])
        if d and (d.get('context') or {}).get('projectUuid') == proj:
            return True
        run(['project', 'open', '--project-uuid', proj,
             '--allow-discard-unsaved', '--skip-version-check'], timeout=900)
        run(['doc', 'open', pcb, '--project', proj], timeout=900)
        time.sleep(3)
    return False


def main():
    dry = '--dry' in sys.argv
    for group, proj, pcb, name in BOARDS:
        print(f'--- {name}', flush=True)
        with eda_lock(timeout=3600, tag='p3'):
            if not ensure_ctx(proj, pcb):
                print('   CTX LOST', flush=True)
                return 1
            d = run(['pcb', 'list', '--project', proj, '--doc', pcb, '--include-bbox'],
                    f'p3_list_{name}')
            comps = ((d or {}).get('result') or {}).get('components') or []
            j2 = [c for c in comps if c.get('designator') == 'J2']
            if len(j2) != 1:
                print('   J2 not found (components=%d)' % len(comps), flush=True)
                return 1
            c = j2[0]
            b = c.get('bbox') or {}
            cy = (b.get('minY', 0) + b.get('maxY', 0)) / 2
            print('   J2 pid=%s layer=%s anchor=(%s,%s) centre_y=%.3f  components=%d'
                  % (c['primitiveId'], c['layer'], c['x'], c['y'], cy, len(comps)), flush=True)
            if c['layer'] == TARGET_LAYER and abs(cy - TARGET[1]) < 0.05:
                print('   already at target', flush=True)
                continue
            if dry:
                continue
            pid = c['primitiveId']
            if c['layer'] != TARGET_LAYER:
                r = run(['pcb', 'modify', '--project', proj, '--doc', pcb, '--id', pid,
                         '--patch', json.dumps({'layer': TARGET_LAYER})], f'p3_layer_{name}')
                print('   patch layer ok=%s' % ((r or {}).get('ok')), flush=True)
            r = run(['pcb', 'modify', '--project', proj, '--doc', pcb, '--id', pid,
                     '--center', '--x', str(TARGET[0]), '--y', str(TARGET[1])],
                    f'p3_center_{name}')
            print('   center ok=%s' % ((r or {}).get('ok')), flush=True)
            run(['pcb', 'save', '--project', proj, '--doc', pcb], timeout=900)
            run(['doc', 'reload', '--project', proj, '--doc', pcb], timeout=900)
            d = run(['pcb', 'list', '--project', proj, '--doc', pcb, '--include-bbox'],
                    f'p3_verify_{name}')
            comps = ((d or {}).get('result') or {}).get('components') or []
            j2 = [x for x in comps if x.get('designator') == 'J2']
            if j2:
                c = j2[0]
                b = c.get('bbox') or {}
                cy = (b.get('minY', 0) + b.get('maxY', 0)) / 2
                cx = (b.get('minX', 0) + b.get('maxX', 0)) / 2
                ok = abs(cx - TARGET[0]) <= 0.05 and abs(cy - TARGET[1]) <= 0.05 \
                    and c['layer'] == TARGET_LAYER
                print('   verify layer=%s centre=(%.3f, %.3f) %s'
                      % (c['layer'], cx, cy, 'PASS' if ok else 'FAIL'), flush=True)
                if not ok:
                    return 1
    print('P3 done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
