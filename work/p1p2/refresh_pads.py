#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Refresh connector pad records for the boards touched by P1/P2/P3.

The seam gate reads a pad snapshot taken at 04:58; P1/P2 moved B09A-1's J3/J4
and P3 moved J2 on four end boards, so those five entries are stale.  This
script re-reads ONLY those boards (`pcb list --include-pads --include-bbox`),
merges them into a copy of the snapshot and leaves every other board untouched
(the other 52 boards were not edited by P1~P3).

usage: refresh_pads.py [--dry]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
SRC = 'work/SYSTEM_VERIFY_20261204/connector_pads_fresh.json'
DST = 'work/SYSTEM_VERIFY_20261204/connector_pads_after_p123.json'
OUT = 'work/p1p2'

TOUCHED = [('B09A_FC2', 'dd45b3642e5d47e3ac763f4cfff3b711', 'ba3ae32f5264dc92', 'B09A-1_FC2'),
           ('B05A_POOL1', '2a6c04d9a5634c1a9af943051daac1b3', '52c5ea1d2944005e', 'B05A-4_POOL1'),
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
        d = jl(last)
        if r.returncode == 0 and d and d.get('ok', True):
            return d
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
    snap = json.load(open(SRC, encoding='utf-8'))
    byname = {b['board']: b for b in snap}
    for group, proj, pcb, name in TOUCHED:
        print('---', name, flush=True)
        with eda_lock(timeout=3600, tag='refresh'):
            if not ensure_ctx(proj, pcb):
                print('   CTX LOST', flush=True)
                return 1
            d = run(['pcb', 'list', '--project', proj, '--doc', pcb,
                     '--include-pads', '--include-bbox'], 'refresh_' + name)
            comps = ((d or {}).get('result') or {}).get('components') or []
            conns = []
            for c in comps:
                if str(c.get('designator', '')).upper() not in ('J1', 'J2', 'J3', 'J4'):
                    continue
                pads = []
                for p in (c.get('pads') or []):
                    pads.append(dict(n=str(p.get('n')).strip(),
                                     net=(p.get('net') or ''),
                                     x=float(p['x']), y=float(p['y']),
                                     layer=p.get('layer')))
                if len(pads) != 60:
                    print('   %s has %d pads, skipped' % (c['designator'], len(pads)),
                          flush=True)
                    continue
                old = None
                for oc in (byname.get(name) or {}).get('connectors', []):
                    if oc['designator'] == c['designator']:
                        old = oc
                fp = (old or {}).get('footprint') or dict(
                    libraryUuid=proj, uuid=c.get('uniqueId'),
                    name=c.get('manufacturerId') or c.get('name'))
                conns.append(dict(designator=c['designator'], footprint=fp,
                                  layer=c['layer'], x=float(c['x']), y=float(c['y']),
                                  pads=pads))
            print('   components=%d connectors=%d'
                  % (len(comps), len(conns)), flush=True)
            if dry:
                continue
            e = byname.get(name) or dict(group=group, module=group.split('_')[0],
                                         board=name, pcb=pcb)
            e.update(totalComponents=len(comps),
                     connectors=sorted(conns, key=lambda x: x['designator']))
            byname[name] = e
    out = [byname[b['board']] for b in snap]
    json.dump(out, open(DST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', DST, 'boards', len(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
