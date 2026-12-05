#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make every end board's connectors obey the module rule.

first board : J3 (functional, down side) and J4 (spare, up side), both on L2
last board  : J1 (functional, up side) and J2 (spare, down side), both on L1

The defective boards carry both connectors on the SAME side but one per face,
so nothing can be plugged in.  Fixing a connector means
  * `pcb modify --patch {"layer":N}`   (flips the footprint: pad rows mirror)
  * `pcb modify --center --x 1968 --y <bbox centre>`  (K45: L2 = pad centre +
    29.881, L1 = pad centre - 29.881)
and then re-pouring, because the moved part may sit in a power pour.

This script ONLY moves connectors.  Re-routing the functional nets that were
wired to the old pad positions is a separate, later step (the user's order:
connectors first, verify, then route).

usage: connector_fix.py <board>=<first|last> ...   [--dry]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PROJECTS = {
    'B07A': '78a055e2e4a14292a593ca57aec5a066',
    'B08A': '197637d5cdfa4d5cbfd230d61ead03b7',
    'B09A': 'dd45b3642e5d47e3ac763f4cfff3b711',
    'B10A': '5e8116b7091c4a7cbbeb685238d0ff3b',
    'B05A': '2a6c04d9a5634c1a9af943051daac1b3',
}
# final bbox centres (pads unchanged for a flip at the same side)
TOP_Y = 3052.762        # L2 上侧 : pad centre 3022.881 + 29.881
BOT_L2 = 235.3464534    # L2 下侧 : pad centre 205.465 + 29.881
BOT_L1 = 175.5845       # L1 下侧 : pad centre 205.465 - 29.881
UP_L1 = 2993.0          # L1 上侧 : pad centre 3022.881 - 29.881


def jl(txt):
    idx = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not idx:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(idx):])[0]
    except Exception:
        return None


def call(args, timeout=900, tries=2):
    last = ''
    for _ in range(tries):
        try:
            w = my_window()
        except Exception:
            time.sleep(8)
            continue
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        last = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            return 0, last
        time.sleep(4)
    return 1, last


def docs_of(g, uuid):
    call(['project', 'open', '--project-uuid', uuid,
          '--allow-discard-unsaved', '--skip-version-check'], timeout=900)
    rc, txt = call(['doc', 'ls'], timeout=300)
    rows = []
    for line in txt.splitlines():
        parts = line.replace('★', ' ').split()
        if len(parts) >= 3 and parts[0] == 'pcb' and parts[1].startswith(g + '-'):
            rows.append((parts[1], parts[2]))
    rows.sort(key=lambda x: int(''.join(c for c in x[0].split('-')[1].split('_')[0] if c.isdigit()) or 0))
    return rows


def comps(rec):
    return {str(c.get('designator') or '').upper(): c
            for c in (rec.get('result') or {}).get('components') or []}


def fix_board(name, kind, proj, duuid):
    rc, txt = call(['pcb', 'list', '--include-bbox', '--project', proj, '--doc', duuid],
                   timeout=900)
    cs = comps(jl(txt) or {})
    print('  %s: %s' % (name, ' '.join('%s L%s' % (d, cs[d]['layer']) for d in sorted(cs)
                                       if d in ('J1', 'J2', 'J3', 'J4'))), flush=True)
    if kind == 'first':
        jobs = [('J3', 2, BOT_L2), ('J4', 2, TOP_Y)]
    else:
        jobs = [('J2', 1, BOT_L1)]
    for d, layer, cy in jobs:
        c = cs.get(d)
        if not c:
            print('    %s missing!' % d, flush=True)
            continue
        if c.get('layer') != layer:
            call(['pcb', 'modify', '--id', c['primitiveId'],
                  '--patch', json.dumps({'layer': layer}),
                  '--project', proj, '--doc', duuid], timeout=600)
            print('    %s layer -> %d' % (d, layer), flush=True)
        call(['pcb', 'modify', '--id', c['primitiveId'], '--center',
              '--x', '1968', '--y', str(cy),
              '--project', proj, '--doc', duuid], timeout=600)
        print('    %s centre -> (1968, %.3f)' % (d, cy), flush=True)
    call(['pcb', 'save', '--project', proj, '--doc', duuid], timeout=900)
    call(['pcb', 'pour-rebuild', '--project', proj, '--doc', duuid], timeout=1800)
    call(['pcb', 'save', '--project', proj, '--doc', duuid], timeout=900)
    rc, txt = call(['pcb', 'list', '--include-bbox', '--project', proj, '--doc', duuid],
                   timeout=900)
    cs = comps(jl(txt) or {})
    for d in ('J1', 'J2', 'J3', 'J4'):
        if d in cs:
            b = cs[d].get('bbox') or {}
            print('    %s L%s centre %.2f' % (d, cs[d].get('layer'),
                                              (b.get('minY', 0) + b.get('maxY', 0)) / 2), flush=True)


def main():
    dry = '--dry' in sys.argv
    todo = [a for a in sys.argv[1:] if '=' in a]
    if dry:
        print('would fix:', todo)
        return 0
    with eda_lock(timeout=6 * 3600, tag='connector-fix'):
        for item in todo:
            name, _, kind = item.partition('=')
            g = name.split('-')[0]
            proj = PROJECTS[g]
            docs = docs_of(g, proj)
            duuid = None
            for nm, u in docs:
                if nm.split('_')[0] == name:
                    duuid = u
            if not duuid:
                print('%s: document not found (%s)' % (name, [d[0] for d in docs]), flush=True)
                continue
            print('== %s (%s)' % (name, kind), flush=True)
            fix_board(name, kind, proj, duuid)
    return 0


if __name__ == '__main__':
    sys.exit(main())
