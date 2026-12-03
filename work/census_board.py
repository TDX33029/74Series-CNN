#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only copper census for one board: opens project+doc, lists tracks/vias,
then reports how many routable signals nets carry copper vs the board dump.

usage: census_board.py <spec.json> [<dump.json>]
spec: {"key":..., "project":..., "pcb":..., "name":...}
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=900, retries=3):
    txt = ''
    for i in range(retries):
        w = live_win()
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        txt = r.stdout + ('\n' + r.stderr if r.stderr and r.stderr.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if r.returncode == 0:
            return 0, txt
        print('  retry', i + 1, txt.strip().splitlines()[-1][:110] if txt.strip() else '',
              flush=True)
        time.sleep(4)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + p)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    outdir = os.path.join('work', spec['key'], 'census')
    os.makedirs(outdir, exist_ok=True)
    proj, pcb = spec['project'], spec['pcb']
    common = ['--project', proj, '--doc', pcb]
    run(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
         '--skip-version-check'], timeout=300)
    run(['doc', 'open', pcb, '--project', proj], timeout=300)
    run(['pcb', 'track-list'] + common, out=os.path.join(outdir, 'tracks.json'), timeout=1200)
    run(['pcb', 'via-list'] + common, out=os.path.join(outdir, 'vias.json'), timeout=1200)
    tr = jl(os.path.join(outdir, 'tracks.json'))['result']
    vl = jl(os.path.join(outdir, 'vias.json'))['result']
    per = collections.Counter()
    for l in tr.get('lines') or []:
        if l.get('net'):
            per[l['net']] += 1
    for v in vl.get('vias') or []:
        if v.get('net'):
            per[v['net']] += 1
    rec = {'board': spec['key'], 'tracks': tr.get('count'), 'vias': vl.get('count'),
           'nets_with_copper': len(per)}
    if len(sys.argv) > 2:
        d = json.load(open(sys.argv[2], encoding='utf-8'))
        pads = collections.Counter()
        for c in d['components']:
            for p in c.get('pads') or []:
                n = p.get('net')
                if n:
                    pads[n] += 1
        EX = {'GND', '+5V', '+VLED', ''}
        routable = [n for n in pads if n not in EX
                    and not n.startswith('UNCONNECTED-') and pads[n] >= 2]
        miss = [n for n in routable if not per.get(n)]
        rec.update(routable=len(routable),
                   routed=[n for n in routable if per.get(n)].__len__(),
                   missing=len(miss), missing_nets=miss)
    print(json.dumps({k: v for k, v in rec.items() if k != 'missing_nets'},
                     ensure_ascii=False), flush=True)
    json.dump(rec, open(os.path.join(outdir, 'census.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=1800, tag='census'):
        sys.exit(main())
