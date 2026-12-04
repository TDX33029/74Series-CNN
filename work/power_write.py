#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Finish a board's power: pour, stub the stranded pads, stitch dead islands.

Per board, in one EDA write session (single-writer lock, my window only):

  1. round 0: rip the three power nets (tracks/vias only; pours stay) so the
     copper is rebuilt from scratch instead of layered on stale stubs
  2. pour-rebuild + save + reload, then read the authoritative state:
     poured-list (copper polygons), DRC (which pads sit on dead copper), via-list
  3. offline: work/power_fanout.py picks a via site inside the plane's main
     copper for every stranded pad; work/island_vias.py stitches copper islands
     that touch no pad at all
  4. write the stubs/vias with `pcb track` / `pcb via` (plan-apply refuses them:
     it reconciles track length per net and the editor trims a stub by the via)
  5. pour-rebuild + DRC: count power pads still unconnected and clearance errors

usage: power_write.py <board> [--rounds 3] [--no-islands] [--dry]
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAYERS = [1, 2, 15, 16, 17, 18]          # plan index 0..5 -> EasyEDA layer id
POWER = ('GND', '+5V', '+VLED')
PLANES = [('GND', 1), ('+5V', 2), ('GND', 15), ('+5V', 16), ('GND', 17), ('+VLED', 18)]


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


def run(args, out=None, timeout=1800, retries=5, quiet=True):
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
        if not quiet:
            print('   retry', i + 1, (txt.strip().splitlines() or [''])[-1][:110], flush=True)
        time.sleep(4)
    return rc, txt


def ctx_project():
    rc, txt = run(['project', 'info'], timeout=120, retries=2)
    try:
        i = txt.find('{')
        d, _ = json.JSONDecoder().raw_decode(txt[i:])
        return (d.get('context') or {}).get('projectUuid')
    except Exception:
        return None


def ensure_ctx(proj, pcb, tries=8):
    """The window can slip back to another project mid-run (the app finishes a
    queued tab switch), and every write then fails with '--doc guard: no
    connected window for project'.  Re-open and wait until the context sticks."""
    for i in range(tries):
        if ctx_project() == proj:
            return True
        run(['project', 'open', '--project-uuid', proj,
             '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
        run(['doc', 'open', pcb, '--project', proj], timeout=600)
        time.sleep(3)
    return ctx_project() == proj


def drc_rows(path):
    try:
        s = open(path, encoding='utf-8').read()
        d, _ = json.JSONDecoder().raw_decode(s.lstrip())
    except Exception:
        return None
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
    walk(d.get('result') or {})
    return rows


def write_plan(plan, common, proj, pcb, tag, made=None):
    """One CLI call per primitive (no batch command exists for typed copper).

    `made` collects (kind, primitiveId, net, x, y) so the cleaner can delete
    exactly the primitives that DRC later rejects.
    """
    miss = 0

    def note(kind, txt, net, x, y):
        if made is None:
            return
        try:
            i = txt.find('{')
            d, _ = json.JSONDecoder().raw_decode(txt[i:])
            pid = (d.get('result') or {}).get('primitiveId')
            if pid:
                made.append(dict(kind=kind, id=pid, net=net, x=x, y=y))
        except Exception:
            pass

    for e in plan:
        net = e['net']
        for s in e.get('lines') or []:
            lay = LAYERS[s['Layer']] if 0 <= s['Layer'] < 6 else 1
            rc, t = run(['pcb', 'track', '--x1', f"{s['X1']:.2f}",
                         '--y1', f"{s['Y1']:.2f}", '--x2', f"{s['X2']:.2f}",
                         '--y2', f"{s['Y2']:.2f}", '--layer', str(lay),
                         '--width', f"{e.get('width') or 6}", '--net', net] + common,
                        timeout=180, retries=3)
            if rc:
                miss += 1
                print(f'   track fail {net} {s} :: '
                      f'{(t.strip().splitlines() or [""])[-1][:90]}', flush=True)
                if miss >= 4 and ensure_ctx(proj, pcb):
                    miss = 0
            else:
                note('track', t, net, (s['X1'] + s['X2']) / 2.0, (s['Y1'] + s['Y2']) / 2.0)
        for v in e.get('vias') or []:
            rc, t = run(['pcb', 'via', '--x', f'{v[0]:.2f}', '--y', f'{v[1]:.2f}',
                         '--hole', '12', '--diameter', '24', '--net', net] + common,
                        timeout=180, retries=3)
            if rc:
                miss += 1
                print(f'   via fail {net} {v} :: '
                      f'{(t.strip().splitlines() or [""])[-1][:90]}', flush=True)
                if miss >= 4 and ensure_ctx(proj, pcb):
                    miss = 0
            else:
                note('via', t, net, v[0], v[1])
    return miss


def main():
    name = sys.argv[1]
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 3
    do_islands = '--no-islands' not in sys.argv
    topup = '--topup' in sys.argv     # keep existing power copper; only fill gaps
    dry = '--dry' in sys.argv
    b = load_board(name)
    proj, pcb = b['project_uuid'], b['pcb']
    outdir = os.path.join('work', 'pours', name)
    os.makedirs(outdir, exist_ok=True)
    common = ['--project', proj, '--doc', pcb]
    fp = os.path.join('work', 'fanout', name, 'plan_fanout.json')
    ip = os.path.join('work', 'fanout', name, 'plan_islands.json')
    t_board = time.time()
    with eda_lock(timeout=7200, tag='pwr'):
        for rnd in range(rounds):
            t0 = time.time()
            print(f'=== {name} round {rnd}', flush=True)
            ok = ensure_ctx(proj, pcb)
            print('  ctx ok' if ok else '  CTX LOST', flush=True)
            if rnd == 0 and topup:
                # read the board as it is (no rip-up) and plan only the gaps
                run(['pcb', 'poured-list'] + common,
                    out=os.path.join(outdir, 'poured.json'), timeout=900)
                run(['pcb', 'drc'] + common, out=os.path.join(outdir, 'drc.json'),
                    timeout=3600)
            elif rnd == 0:
                # the six alternating pours must exist before anything else
                run(['pcb', 'pour-list'] + common,
                    out=os.path.join(outdir, 'pourlist.json'), timeout=600)
                have = set()
                try:
                    for q in jl(os.path.join(outdir, 'pourlist.json'))['result']['pours']:
                        have.add((q.get('net'), q.get('layer')))
                except Exception:
                    pass
                for net, layer in PLANES:
                    if (net, layer) in have:
                        continue
                    rc, t = run(['pcb', 'pour-fit', '--net', net, '--layer', str(layer),
                                 '--inset', '10'] + common, timeout=900)
                    print(f'  pour-fit {net} L{layer} rc={rc}', flush=True)
                for net in POWER:
                    run(['pcb', 'rip-up', '--net', net] + common, timeout=900)
                run(['pcb', 'save'] + common)
                run(['doc', 'reload'] + common, timeout=900)
                run(['pcb', 'pour-rebuild'] + common, timeout=2400)
                run(['pcb', 'save'] + common)
                run(['doc', 'reload'] + common, timeout=900)
                run(['pcb', 'poured-list'] + common,
                    out=os.path.join(outdir, 'poured.json'), timeout=900)
                run(['pcb', 'drc'] + common, out=os.path.join(outdir, 'drc.json'),
                    timeout=3600)
            else:
                # the previous round ended with a rebuild + DRC; that DRC is the
                # authoritative list of what is still stranded
                prev = os.path.join(outdir, f'drc_pwr_{rnd - 1}.json')
                if os.path.exists(prev):
                    open(os.path.join(outdir, 'drc.json'), 'w', encoding='utf-8').write(
                        open(prev, encoding='utf-8').read())
            run(['pcb', 'via-list'] + common,
                out=os.path.join(outdir, 'vias.json'), timeout=600)
            run(['pcb', 'track-list', '--precise'] + common,
                out=os.path.join(outdir, 'tracks.json'), timeout=1800)
            # offline planning
            r = subprocess.run([sys.executable, 'work/power_fanout.py', name],
                               capture_output=True, text=True, encoding='utf-8',
                               errors='replace', timeout=3600)
            open(os.path.join(outdir, f'fanout_{rnd}.log'), 'w',
                 encoding='utf-8').write((r.stdout or '') + (r.stderr or ''))
            if r.returncode != 0:
                print('  fanout FAILED', (r.stderr or '')[-300:], flush=True)
            plan = jl(fp) if os.path.exists(fp) else []
            if do_islands:
                r2 = subprocess.run([sys.executable, 'work/island_vias.py', name],
                                    capture_output=True, text=True, encoding='utf-8',
                                    errors='replace', timeout=3600)
                open(os.path.join(outdir, f'island_{rnd}.log'), 'w',
                     encoding='utf-8').write((r2.stdout or '') + (r2.stderr or ''))
            islands = []
            if do_islands and os.path.exists(ip):
                try:
                    islands = [p for p in jl(ip) if p.get('x') is not None]
                except Exception:
                    islands = []
            n_tr = sum(len(e.get('lines') or []) for e in plan)
            n_vi = sum(len(e.get('vias') or []) for e in plan)
            print(f'  plan: {n_tr} track segs, {n_vi} stub vias, '
                  f'{len(islands)} island vias', flush=True)
            if dry:
                return 0
            made = []
            if plan:
                write_plan(plan, common, proj, pcb, 'stub', made)
            for p in islands:
                rc, t = run(['pcb', 'via', '--x', f"{p['x']:.2f}", '--y', f"{p['y']:.2f}",
                             '--hole', '12', '--diameter', '24', '--net', p['net']] + common,
                            timeout=180, retries=3)
                if rc:
                    print(f"   island via fail {p} :: "
                          f"{(t.strip().splitlines() or [''])[-1][:80]}", flush=True)
                else:
                    try:
                        i = t.find('{')
                        d, _ = json.JSONDecoder().raw_decode(t[i:])
                        pid = (d.get('result') or {}).get('primitiveId')
                        if pid:
                            made.append(dict(kind='via', id=pid, net=p['net'],
                                             x=p['x'], y=p['y']))
                    except Exception:
                        pass
            mp = os.path.join(outdir, 'written.json')
            try:
                all_made = jl(mp) if os.path.exists(mp) else []
            except Exception:
                all_made = []
            all_made += made
            json.dump(all_made, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            run(['pcb', 'pour-rebuild'] + common, timeout=2400)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            dpath = os.path.join(outdir, f'drc_pwr_{rnd}.json')
            run(['pcb', 'drc'] + common, out=dpath, timeout=3600)
            rows = drc_rows(dpath)
            if rows is None:
                print('  drc unreadable', flush=True)
                continue
            pw = collections.Counter(r.get('net') or '?'
                                     for r in rows
                                     if r['errorType'] == 'Connection Error'
                                     and (r.get('net') or '?') in POWER)
            cle = collections.Counter()
            for r in rows:
                if r['errorType'] != 'Clearance Error':
                    continue
                e = (r.get('explanation') or {}).get('errData') or {}
                a = str(e.get('obj1Type') or '') + '->' + str(e.get('obj2Type') or '')
                if 'Hole' in a and 'Hole' in a:
                    a = 'hole-hole'
                cle[a] += 1
            print(f'  drc: power-unconnected={sum(pw.values())} {dict(pw)} '
                  f'clearance={sum(cle.values())} {dict(cle)} '
                  f'[{time.time() - t0:.0f}s]', flush=True)
            if not pw:
                break
    print(f'board {name} done in {(time.time() - t_board) / 60:.1f} min', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
