#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply a small delta plan to one board without a board-wide rip-up.

usage: apply_delta.py <spec.json> <plan.json> <outdir>
spec: {"key":"B09A-12","project":"...","pcb":"...","name":"B09A-12_FC2_PCB"}

Sequence: open project/doc -> copper census (confirm target nets are empty) ->
plan-apply one chunk -> save -> reload -> copper census -> DRC.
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
        print(f'   retry({attempt+1}) window={win}: '
              f'{txt.strip().splitlines()[-1][:120] if txt.strip() else ""}', flush=True)
        time.sleep(5)
    return 1, txt


def jl(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + path + ': ' + s[-160:])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def census(path_tracks, path_vias, targets):
    tr = jl(path_tracks)['result']
    vl = jl(path_vias)['result']
    per = collections.Counter()
    for l in tr.get('lines', []):
        if l.get('net'):
            per[l['net']] += 1
    for v in vl.get('vias', []):
        if v.get('net'):
            per[v['net']] += 1
    return tr.get('count'), vl.get('count'), {n: per.get(n, 0) for n in targets}


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    plan_path = sys.argv[2]
    outdir = sys.argv[3]
    os.makedirs(outdir, exist_ok=True)
    key, proj, pcb, name = spec['key'], spec['project'], spec['pcb'], spec['name']
    plan = json.load(open(plan_path, encoding='utf-8'))
    targets = [e['net'] for e in plan]
    want_lines = sum(len(e['lines']) for e in plan)
    want_vias = sum(len(e.get('vias') or []) for e in plan)
    print(f'=== apply delta {key} {name} nets={len(plan)} lines={want_lines} vias={want_vias}',
          flush=True)
    rec = {'board': key, 'plan_nets': targets, 'plan_lines': want_lines,
           'plan_vias': want_vias}
    common = ['--project', proj, '--doc', pcb]
    win = live_win()
    run(['project', 'open', '--window', win, '--project-uuid', proj,
         '--allow-discard-unsaved', '--skip-version-check'], timeout=300)
    rc, txt = run(['doc', 'open', pcb, '--project', proj], timeout=300)
    print(f'  doc open rc={rc}', flush=True)
    if rc != 0:
        print(txt[-300:], flush=True)
        return 1

    tp = os.path.join(outdir, 'd_tracks_before.json')
    vp = os.path.join(outdir, 'd_vias_before.json')
    run(['pcb', 'track-list'] + common, out=tp, timeout=1200)
    run(['pcb', 'via-list'] + common, out=vp, timeout=1200)
    c0 = census(tp, vp, targets)
    print(f'  before: {c0[0]} tracks / {c0[1]} vias; targets={c0[2]}', flush=True)
    rec['before'] = c0
    dirty = {n: c for n, c in c0[2].items() if c}
    if dirty:
        print(f'  FAIL target nets already carry copper: {dirty} (must be ripped first)',
              flush=True)
        return 2

    bad = []
    for i in range(0, len(plan), 15):
        ch = plan[i:i + 15]
        cp = os.path.join(outdir, f'd_chunk_{i // 15:02d}.json')
        json.dump(ch, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, txt = run(['pcb', 'plan-apply', '--plan', cp, '--project-uuid', proj,
                       '--layer-map', LAP] + common,
                      out=os.path.join(outdir, f'd_chunk_{i // 15:02d}_apply.json'),
                      timeout=1800)
        try:
            a = jl(os.path.join(outdir, f'd_chunk_{i // 15:02d}_apply.json'))
        except Exception:
            a = {}
        print(f'  chunk {i // 15} ({len(ch)} nets) rc={rc} ok={a.get("ok")} '
              f'lines={a.get("linesCreated")} vias={a.get("viasCreated")}', flush=True)
        rec.setdefault('chunks', []).append(
            {'chunk': i // 15, 'nets': len(ch), 'ok': bool(a.get('ok')),
             'lines': a.get('linesCreated'), 'vias': a.get('viasCreated')})
        if not a.get('ok'):
            bad.extend(e['net'] for e in ch)
        # K53: save after every chunk so a hang only loses one chunk
        run(['pcb', 'save'] + common, out=os.path.join(outdir, f'd_save_{i // 15:02d}.txt'))
        rc2, _ = run(['doc', 'reload'] + common, timeout=900,
                     out=os.path.join(outdir, f'd_reload_{i // 15:02d}.txt'))
        if rc2 != 0:
            run(['doc', 'open', pcb, '--project', proj], timeout=300)
    rec['failed_chunks'] = bad
    print(f'  failed chunks: {len(bad)} nets', flush=True)
    rc, txt = run(['doc', 'reload'] + common, timeout=900,
                  out=os.path.join(outdir, 'd_reload.txt'))
    print(f'  save+reload rc={rc}', flush=True)
    if rc != 0:
        run(['doc', 'open', pcb, '--project', proj], timeout=300)

    t1 = os.path.join(outdir, 'd_tracks_after.json')
    v1 = os.path.join(outdir, 'd_vias_after.json')
    run(['pcb', 'track-list'] + common, out=t1, timeout=1200)
    run(['pcb', 'via-list'] + common, out=v1, timeout=1200)
    c1 = census(t1, v1, targets)
    print(f'  after:  {c1[0]} tracks / {c1[1]} vias; targets={c1[2]} '
          f'(want +{want_lines}/+{want_vias})', flush=True)
    rec['after'] = c1
    # the engine may split one collinear segment into two tracks, so allow +-2
    ok = abs((c1[0] - c0[0]) - want_lines) <= 2 and abs((c1[1] - c0[1]) - want_vias) <= 2 \
        and all(c1[2][n] > 0 for n in targets)
    print(f'  copper delta check {"OK" if ok else "FAIL"}', flush=True)

    run(['pcb', 'drc'] + common, out=os.path.join(outdir, 'd_drc.json'), timeout=3600)
    try:
        d = jl(os.path.join(outdir, 'd_drc.json'))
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
        print('  conn nets', sorted(rec['drc_nets'].items(), key=lambda t: -t[1])[:10],
              flush=True)
    rec['ok'] = bool(ok)
    json.dump(rec, open(os.path.join(outdir, 'd_apply_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0 if ok else 2


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='apply-delta'):
        sys.exit(main())
