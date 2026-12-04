#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Move the front IC block up by dy, re-route from scratch, verify.

usage: move_block_apply.py <spec.json> <moved.json> <dy> <plan.json> <outdir>
spec: {"key":"B07A-1","project":"...","pcb":"...","name":"..."}
Sequence:
  open -> pcb move --ids ... --dy N -> save/reload -> verify bbox + zero overlap
  -> whole-board rip-up -> save/reload -> chunked plan-apply -> save/reload
  -> copper census -> DRC
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
IPS = []


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=1200, retries=6):
    txt = ''
    for i in range(retries):
        # The connector re-registers with a NEW windowId after a project/doc
        # switch (v1.24), so the lookup can legitimately see zero windows for a
        # few seconds.  Wait for it instead of aborting the whole board.
        try:
            w = live_win()
        except Exception as e:
            print('   wait window', i + 1, str(e)[:90], flush=True)
            time.sleep(8)
            continue
        try:
            r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', env=ENV,
                               timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if rc == 0:
            return rc, txt
        print('   retry', i + 1, txt.strip().splitlines()[-1][:110] if txt.strip() else '',
              flush=True)
        time.sleep(5)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + p)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    moved = json.load(open(sys.argv[2], encoding='utf-8'))
    dy = float(sys.argv[3])
    plan = json.load(open(sys.argv[4], encoding='utf-8'))
    outdir = sys.argv[5]
    os.makedirs(outdir, exist_ok=True)
    key, proj, pcb = spec['key'], spec['project'], spec['pcb']
    common = ['--project', proj, '--doc', pcb]
    rec = {'board': key, 'dy': dy, 'moved': moved, 'nets': len(plan),
           'lines': sum(len(e['lines']) for e in plan),
           'vias': sum(len(e.get('vias') or []) for e in plan)}
    print(f'=== {key}: move {len(moved)} ICs by dy={dy}; plan {rec["nets"]} nets '
          f'{rec["lines"]} lines {rec["vias"]} vias', flush=True)

    run(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
         '--skip-version-check'], timeout=300)
    rc, txt = run(['doc', 'open', pcb, '--project', proj], timeout=300)
    print('  doc open rc', rc, flush=True)

    ok = True
    bad = []
    if moved:
        # 1) current geometry
        run(['pcb', 'list', '--include-bbox'] + common, out=outdir + '/mb_list_before.json')
        lst = jl(outdir + '/mb_list_before.json')
        comps = lst.get('result', lst).get('components') or lst.get('components') or []
        bydes = {(c.get('designator') or c.get('des')): c for c in comps}
        ids = []
        before = {}
        for d in moved:
            c = bydes.get(d)
            if not c:
                print('  FAIL missing', d, flush=True)
                return 1
            ids.append(c.get('primitiveId') or c.get('id'))
            bb = c['bbox']
            before[d] = ((bb['minX'] + bb['maxX']) / 2, (bb['minY'] + bb['maxY']) / 2)

        # 2) move as one rigid block
        rc, txt = run(['pcb', 'move', '--ids', ','.join(ids), '--dy', f'{dy}'] + common,
                      out=outdir + '/mb_move.json', timeout=900)
        print('  move rc', rc, flush=True)
        if rc != 0:
            print('  ', txt[-300:], flush=True)
            return 1
        run(['pcb', 'save'] + common, out=outdir + '/mb_save.txt')
        rc, _ = run(['doc', 'reload'] + common, timeout=900, out=outdir + '/mb_reload.txt')
        print('  save+reload', rc, flush=True)
        if rc != 0:
            run(['doc', 'open', pcb, '--project', proj], timeout=300)

        # 3) verify
        run(['pcb', 'dump'] + common, out=outdir + '/mb_dump.json', timeout=1200)
        d = jl(outdir + '/mb_dump.json')
        dc = {c['designator']: c for c in d['components']}

        def cen(c):
            bb = c['bbox']
            return ((bb['minX'] + bb['maxX']) / 2, (bb['minY'] + bb['maxY']) / 2)

        worst = 0.0
        for name in moved:
            dx, dyy = cen(dc[name])[0] - before[name][0], cen(dc[name])[1] - before[name][1]
            worst = max(worst, abs(dyy - dy), abs(dx))
            if abs(dyy - dy) > 2 or abs(dx) > 2:
                ok = False
                print(f'  FAIL {name} delta=({dx:.2f},{dyy:.2f})', flush=True)
        print(f'  moved verify: worst deviation {worst:.3f} mil -> '
              f'{"OK" if ok else "FAIL"}', flush=True)
        # overlap check across all front parts
        fr = [c for c in d['components'] if int(c.get('layer') or 1) == 1 and c.get('bbox')]
        for i in range(len(fr)):
            for k in range(i + 1, len(fr)):
                a, b = fr[i]['bbox'], fr[k]['bbox']
                if (a['minX'] < b['maxX'] and b['minX'] < a['maxX'] and
                        a['minY'] < b['maxY'] and b['minY'] < a['maxY']):
                    bad.append((fr[i]['designator'], fr[k]['designator']))
        print(f'  front bbox overlaps: {len(bad)} {bad[:4]}', flush=True)
    else:
        print('  no component move (layout unchanged); rip + apply only', flush=True)
    rec['moved_ok'] = ok
    rec['overlaps'] = bad[:20]
    if not ok or bad:
        json.dump(rec, open(outdir + '/mb_summary.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        return 2

    # 4) whole-board rip-up (every track belongs to a target net here)
    rc, txt = run(['pcb', 'rip-up'] + common, out=outdir + '/mb_ripup.json', timeout=1800)
    print('  rip-up rc', rc, flush=True)
    run(['pcb', 'save'] + common, out=outdir + '/mb_save2.txt')
    rc, _ = run(['doc', 'reload'] + common, timeout=900, out=outdir + '/mb_reload2.txt')
    if rc != 0:
        run(['doc', 'open', pcb, '--project', proj], timeout=300)
    run(['pcb', 'track-list'] + common, out=outdir + '/mb_tracks0.json')
    run(['pcb', 'via-list'] + common, out=outdir + '/mb_vias0.json')
    t0 = jl(outdir + '/mb_tracks0.json')['result'].get('count')
    v0 = jl(outdir + '/mb_vias0.json')['result'].get('count')
    print(f'  after rip: {t0} tracks / {v0} vias', flush=True)

    # 5) chunked apply
    bad_chunks = []
    for i in range(0, len(plan), 15):
        ch = plan[i:i + 15]
        cp = os.path.join(outdir, f'mb_chunk_{i // 15:02d}.json')
        json.dump(ch, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, txt = run(['pcb', 'plan-apply', '--plan', cp, '--project-uuid', proj,
                       '--layer-map', LAP] + common,
                      out=os.path.join(outdir, f'mb_chunk_{i // 15:02d}_apply.json'),
                      timeout=1800)
        try:
            a = jl(os.path.join(outdir, f'mb_chunk_{i // 15:02d}_apply.json'))
        except Exception:
            a = {}
        print(f'  chunk {i // 15} ({len(ch)} nets) ok={a.get("ok")} '
              f'lines={a.get("linesCreated")} vias={a.get("viasCreated")}', flush=True)
        if not a.get('ok'):
            bad_chunks.extend(e['net'] for e in ch)
        run(['pcb', 'save'] + common)
        rc2, _ = run(['doc', 'reload'] + common, timeout=900)
        if rc2 != 0:
            run(['doc', 'open', pcb, '--project', proj], timeout=300)
    rec['failed_chunks'] = bad_chunks
    run(['pcb', 'save'] + common)
    rc, _ = run(['doc', 'reload'] + common, timeout=900)
    if rc != 0:
        run(['doc', 'open', pcb, '--project', proj], timeout=300)

    # 6) census + DRC
    run(['pcb', 'track-list'] + common, out=outdir + '/mb_tracks1.json')
    run(['pcb', 'via-list'] + common, out=outdir + '/mb_vias1.json')
    t1 = jl(outdir + '/mb_tracks1.json')['result'].get('count')
    v1 = jl(outdir + '/mb_vias1.json')['result'].get('count')
    print(f'  after apply: {t1} tracks / {v1} vias (+{t1 - (t0 or 0)}/+{v1 - (v0 or 0)})',
          flush=True)
    rec['tracks'] = t1
    rec['vias'] = v1
    run(['pcb', 'drc'] + common, out=outdir + '/mb_drc.json', timeout=3600)
    c = collections.Counter()
    nets = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                et = n['errorType']
                ex = n.get('explanation', {}).get('errData', {})
                if ex.get('errorType') and ex['errorType'] != et:
                    et = ex['errorType']
                c[et] += 1
                if et == 'Connection Error':
                    nets[ex.get('net') or ex.get('obj1')] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    try:
        walk(jl(outdir + '/mb_drc.json').get('result'))
    except Exception as e:
        c['parse'] = str(e)
    rec['drc'] = dict(c)
    rec['drc_nets'] = dict(nets)
    print('  drc', dict(c), flush=True)
    print('  conn nets', sorted(nets.items(), key=lambda t: -t[1])[:8], flush=True)
    json.dump(rec, open(outdir + '/mb_summary.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=7200, tag='move-block'):
        sys.exit(main())
