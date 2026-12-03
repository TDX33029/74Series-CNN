#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the reworked nets' delta plan (no board-wide rip-up).

usage: phase_c_apply.py <spec.json>
Reads <outdir>/c_plan_delta.json, applies it in chunks, saves, reloads, DRCs.
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=1200, win=None, retries=3):
    txt = ''
    for attempt in range(retries):
        a = args + (['--window', win] if win else [])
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
        time.sleep(5)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    proj, pcb, name = spec['project'], spec['pcb'], spec['name']
    outdir = os.path.join(BASE, 'out', name)
    plan = json.load(open(os.path.join(outdir, 'c_plan_delta.json'), encoding='utf-8'))
    common = ['--project', proj, '--doc', pcb]
    rec = {'board': name, 'nets': len(plan), 'chunks': []}
    print(f'=== apply {name} nets={len(plan)}', flush=True)
    win = live_win()
    run(['project', 'open', '--window', win, '--project-uuid', proj,
         '--allow-discard-unsaved', '--skip-version-check'], timeout=300)
    rc, txt = run(['doc', 'open', pcb, '--project', proj], timeout=300)
    if rc != 0:
        print('  FAIL doc open', txt[-200:], flush=True)
        return 1
    run(['pcb', 'save'] + common)
    run(['doc', 'reload'] + common, timeout=900)
    run(['doc', 'open', pcb, '--project', proj], timeout=300)

    bad = []
    for i in range(0, len(plan), 20):
        ch = plan[i:i + 20]
        cp = os.path.join(outdir, f'c_chunk_{i//20:02d}.json')
        json.dump(ch, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, txt = run(['pcb', 'plan-apply', '--plan', cp, '--project-uuid', proj,
                       '--layer-map', LAP] + common,
                      out=os.path.join(outdir, f'c_chunk_{i//20:02d}_apply.json'), timeout=1800)
        ok = False
        if rc == 0:
            try:
                a = jl(os.path.join(outdir, f'c_chunk_{i//20:02d}_apply.json'))
                ok = bool(a.get('ok'))
                rec['chunks'].append({'chunk': i // 20, 'ok': ok,
                                      'lines': a.get('linesCreated'),
                                      'vias': a.get('viasCreated')})
            except Exception as e:
                rec['chunks'].append({'chunk': i // 20, 'parse': str(e)})
        print(f'  chunk {i//20} ({len(ch)} nets) rc={rc} ok={ok}', flush=True)
        if not ok:
            for e in ch:
                bad.append(e['net'])
        run(['pcb', 'save'] + common)
        run(['doc', 'reload'] + common, timeout=900)
        run(['doc', 'open', pcb, '--project', proj], timeout=300)
    rec['failed_nets'] = bad
    run(['pcb', 'save'] + common)
    run(['doc', 'reload'] + common, timeout=900)
    run(['doc', 'open', pcb, '--project', proj], timeout=300)
    run(['pcb', 'track-list'] + common, out=os.path.join(outdir, 'c_tracks_after.json'))
    run(['pcb', 'via-list'] + common, out=os.path.join(outdir, 'c_vias_after.json'))
    try:
        rec['tracks'] = jl(os.path.join(outdir, 'c_tracks_after.json'))['result']['count']
        rec['vias'] = jl(os.path.join(outdir, 'c_vias_after.json'))['result']['count']
        print(f'  tracks/vias {rec["tracks"]}/{rec["vias"]}', flush=True)
    except Exception as e:
        rec['tracks'] = rec['vias'] = f'err {e}'
    rc, txt = run(['pcb', 'drc'] + common, out=os.path.join(outdir, 'c_drc.json'), timeout=3000)
    try:
        d = jl(os.path.join(outdir, 'c_drc.json'))
        c = collections.Counter()
        nets = collections.Counter()

        def walk(n):
            if isinstance(n, dict):
                if isinstance(n.get('errorType'), str):
                    c[n['errorType']] += 1
                    if n['errorType'] == 'Connection Error':
                        ex = n.get('explanation', {}).get('errData', {})
                        nets[ex.get('net') or ex.get('obj1')] += 1
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(d.get('result'))
        rec['drc'] = dict(c)
        rec['drc_nets'] = dict(nets)
    except Exception as e:
        rec['drc'] = f'err {e}'
    print('  drc', rec.get('drc'), flush=True)
    if isinstance(rec.get('drc_nets'), dict):
        print('  conn nets', sorted(rec['drc_nets'].items(), key=lambda t: -t[1])[:8], flush=True)
    json.dump(rec, open(os.path.join(outdir, 'c_apply_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='phaseC-apply'):
        sys.exit(main())
