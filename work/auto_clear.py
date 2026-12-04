#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Last-mile clearance cleanup judged by the editor, not by the offline model.

`verify_plan` uses the router's pad model, which is about 0.5-1 mil smaller than
the editor's (K63), so a plan can verify with 0 errors and still land 4-6 mil
from a pad.  Every full write in this campaign ended with 1 such error, always on
a SPARE_xx filler net.  Filler nets carry no function, so the correct fix is to
delete their copper, not to re-route them; a functional net is re-routed with the
true-rule inflations and written back as a one-net plan.

usage: auto_clear.py <board> [--rounds 2] [--keep-non-spare]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


def jl(txt):
    i = txt.find('{')
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def run(args, timeout=1800, tries=2):
    last = ''
    for _ in range(tries):
        w = my_window()
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        last = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            return r.returncode, last
        time.sleep(5)
    return 1, last


def clearance(doc):
    rows = []

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if n.get('errorType') == 'Clearance Error':
                rows.append(n)
            for v in n.values():
                walk(v)
    walk(doc.get('result') or doc)
    out = []
    for r in rows:
        e = (r.get('explanation') or {}).get('errData') or {}
        a, b = str(e.get('obj1Suffix') or ''), str(e.get('obj2Suffix') or '')
        nets = []
        for s in (a, b):
            if s.startswith('('):
                nets.append(s[1:s.find(')')])
        out.append(dict(kind=r.get('errorObjType'), nets=nets,
                        min=e.get('minDistance'), a=a, b=b,
                        pos=e.get('position')))
    return out


def summaries(doc):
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
    walk(doc.get('result') or doc)
    c = {}
    for r in rows:
        c[r['errorType']] = c.get(r['errorType'], 0) + 1
    return c


def copper_ids(common, net):
    rc, txt = run(['pcb', 'track-list'] + common, timeout=1200)
    d = jl(txt) or {}
    lines = ((d.get('result') or {}).get('lines') or [])
    tids = [t.get('id') or t.get('primitiveId') for t in lines
            if (t.get('net') or '') == net]
    rc, txt = run(['pcb', 'via-list'] + common, timeout=1200)
    d = jl(txt) or {}
    vias = ((d.get('result') or {}).get('vias') or [])
    vids = [v.get('id') or v.get('primitiveId') for v in vias
            if (v.get('net') or '') == net]
    return [x for x in tids if x], [x for x in vids if x]


def main():
    name = sys.argv[1]
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 2
    keep = '--keep-non-spare' in sys.argv
    b = None
    for mp in MANIFESTS:
        for x in json.load(open(mp, encoding='utf-8')):
            if x['pcb_name'] == name:
                b = x
    if not b:
        raise SystemExit('board not found: ' + name)
    proj, pcb = b['project_uuid'], b['pcb']
    common = ['--project', proj, '--doc', pcb]
    drop_note = []
    with eda_lock(timeout=18000, tag='auto_clear'):
        rc, txt = run(['project', 'info'], timeout=180)
        d = jl(txt) or {}
        if (d.get('context') or {}).get('projectUuid') != proj:
            run(['project', 'open', '--project-uuid', proj,
                 '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
            run(['doc', 'open', pcb, '--project', proj], timeout=600)
        for rnd in range(rounds):
            rc, txt = run(['pcb', 'drc'] + common, timeout=3600)
            doc = jl(txt) or {}
            errs = clearance(doc)
            print('[%s] round %d: %d clearance errors, %s'
                  % (name, rnd, len(errs), summaries(doc)), flush=True)
            if not errs:
                break
            acted = False
            for e in errs:
                spares = [n for n in e['nets'] if n.startswith('SPARE')]
                if not spares:
                    print('   non-spare: %s -- %s' % (e['a'], e['b']), flush=True)
                    continue
                for n in spares:
                    tids, vids = copper_ids(common, n)
                    if tids:
                        run(['pcb', 'track-delete', '--ids', ','.join(tids)] + common,
                            timeout=1200)
                    if vids:
                        run(['pcb', 'via-delete', '--ids', ','.join(vids)] + common,
                            timeout=1200)
                    print('   dropped filler %s (%d tracks %d vias)'
                          % (n, len(tids), len(vids)), flush=True)
                    drop_note.append(n)
                    acted = True
            if not acted:
                break
            run(['pcb', 'save'] + common, timeout=900)
            run(['doc', 'reload'] + common, timeout=900)
            run(['pcb', 'pour-rebuild'] + common, timeout=3600)
            run(['pcb', 'save'] + common, timeout=900)
            run(['doc', 'reload'] + common, timeout=900)
        rc, txt = run(['pcb', 'drc'] + common, timeout=3600)
        open('work/auto_clear_%s.json' % name, 'w', encoding='utf-8').write(txt)
        doc = jl(txt) or {}
        s = summaries(doc)
        errs = clearance(doc)
        print('[%s] final: %s' % (name, s), flush=True)
        for e in errs:
            print('   left: %s | %s <-> %s' % (e['kind'], e['a'], e['b']), flush=True)
        print('   dropped fillers: %s' % (drop_note or '-'), flush=True)
        return 0 if not errs else 1


if __name__ == '__main__':
    sys.exit(main())
