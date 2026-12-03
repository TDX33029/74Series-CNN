#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Phase C prep for one reworked board: rip the affected nets, then snapshot.

usage: phase_c_prep.py <spec.json>
spec: {"key":"B05A-1","project":"...","pcb":"...","name":"B05A-1_POOL1_PCB",
       "rip":["NET1", ...]}
Writes <outdir>/c_tracks.json, c_vias.json, c_dump.json, c_seed.json, c_targets.json
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
INV = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=900, win=None, retries=3):
    txt = ''
    for attempt in range(retries):
        a = args + (['--window', win] if win else [])
        t0 = time.time()
        try:
            r = subprocess.run(['easyeda'] + a, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se and se.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if rc == 0:
            return rc, txt
        win = live_win()
        print(f'   retry({attempt+1}) window={win}: {txt.strip().splitlines()[-1][:120] if txt.strip() else ""}',
              flush=True)
        time.sleep(5)
    return 1, txt


def jl(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + path + ': ' + s[-160:])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    key, proj, pcb, name = spec['key'], spec['project'], spec['pcb'], spec['name']
    outdir = os.path.join(BASE, 'out', name)
    os.makedirs(outdir, exist_ok=True)
    win = live_win()
    common = ['--project', proj, '--doc', pcb]
    print(f'=== prep {key} {name} rip={len(spec.get("rip") or [])} window={win}', flush=True)
    run(['project', 'open', '--window', win, '--project-uuid', proj,
         '--allow-discard-unsaved', '--skip-version-check'], timeout=300)
    rc, txt = run(['doc', 'open', pcb, '--project', proj], timeout=300)
    if rc != 0:
        print('  FAIL doc open', txt[-200:], flush=True)
        return 1

    nets = spec.get('rip') or []
    for i in range(0, len(nets), 40):
        chunk = nets[i:i + 40]
        rc, txt = run(['pcb', 'rip-up', '--net', ','.join(chunk)] + common,
                      out=os.path.join(outdir, f'c_rip_{i//40}.json'), timeout=1200)
        print(f'  rip {i}-{i+len(chunk)-1} rc={rc}', flush=True)
        if rc != 0:
            print('   tail:', txt[-200:].replace('\n', ' '), flush=True)
    run(['pcb', 'save'] + common)
    rc, txt = run(['doc', 'reload'] + common, timeout=900)
    print('  save/reload rc=%d' % rc, flush=True)
    run(['doc', 'open', pcb, '--project', proj], timeout=300)

    run(['pcb', 'track-list'] + common, out=os.path.join(outdir, 'c_tracks.json'), timeout=1200)
    run(['pcb', 'via-list'] + common, out=os.path.join(outdir, 'c_vias.json'), timeout=1200)
    rc, txt = run(['pcb', 'dump', '--include-copper'] + common,
                  out=os.path.join(outdir, 'c_dump.json'), timeout=1200)
    print(f'  dump rc={rc}', flush=True)
    tr = jl(os.path.join(outdir, 'c_tracks.json'))['result']
    vl = jl(os.path.join(outdir, 'c_vias.json'))['result']
    dmp = jl(os.path.join(outdir, 'c_dump.json'))
    print(f'  copper: {tr.get("count")} tracks, {vl.get("count")} vias, '
          f'{len(dmp.get("components") or [])} components', flush=True)

    seed = {}
    for l in tr.get('lines', []):
        n = l.get('net') or ''
        li = INV.get(int(l.get('layer') or 0))
        if li is None or not n:
            continue
        seed.setdefault(n, {'net': n, 'width': 10, 'lines': [], 'vias': [], 'failed': False})
        seed[n]['lines'].append(dict(Layer=li, X1=l['startX'], Y1=l['startY'],
                                     X2=l['endX'], Y2=l['endY']))
    for v in vl.get('vias', []):
        n = v.get('net') or ''
        if not n:
            continue
        seed.setdefault(n, {'net': n, 'width': 10, 'lines': [], 'vias': [], 'failed': False})
        seed[n]['vias'].append([v['x'], v['y']])
    json.dump(list(seed.values()), open(os.path.join(outdir, 'c_seed.json'), 'w',
                                        encoding='utf-8'), ensure_ascii=False)
    targets = spec.get('route') or nets
    json.dump(sorted(targets), open(os.path.join(outdir, 'c_targets.json'), 'w',
                                    encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'  seed nets={len(seed)} targets={len(targets)}', flush=True)
    miss = [n for n in targets if n not in seed]
    print(f'  targets without existing copper: {len(miss)} {miss[:5]}', flush=True)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='phaseC-prep'):
        sys.exit(main())
