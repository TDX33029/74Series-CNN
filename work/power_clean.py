#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Delete exactly the power primitives DRC rejects, so clearance returns to 0.

The offline geometry is good to a fraction of a mil, but the editor rounds and
merges: a via can end up 5.36 mil from a signal track where the rule wants 5.98.
Rather than guess, this tool takes the DRC as the oracle:

  1. read work/pours/<board>/written.json (ids of the primitives we created)
  2. read a fresh DRC; every Clearance Error naming one of our ids condemns it
  3. delete those primitives by id (via-delete / track-delete), record their
     positions in blocked.json so the fanout will not reuse the spot
  4. pour-rebuild, save, reload, DRC again and report

Nothing else is touched: a primitive we did not create is never deleted.

usage: power_clean.py <board> [--rounds 3]
"""
import collections, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POWER = ('GND', '+5V', '+VLED')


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


def run(args, out=None, timeout=1800, retries=5):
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
    for i in range(tries):
        if ctx_project() == proj:
            return True
        run(['project', 'open', '--project-uuid', proj,
             '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
        run(['doc', 'open', pcb, '--project', proj], timeout=600)
        time.sleep(3)
    return ctx_project() == proj


def rows_of(path):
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


def summarise(rows):
    pw = collections.Counter()
    cle = collections.Counter()
    for r in rows:
        e = (r.get('explanation') or {}).get('errData') or {}
        if r['errorType'] == 'Connection Error' and (e.get('net') or '') in POWER:
            pw[e.get('net')] += 1
        elif r['errorType'] == 'Clearance Error':
            cle[f"{e.get('obj1Type')}->{e.get('obj2Type')}"] += 1
    return pw, cle


def main():
    name = sys.argv[1]
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 3
    b = load_board(name)
    proj, pcb = b['project_uuid'], b['pcb']
    outdir = os.path.join('work', 'pours', name)
    common = ['--project', proj, '--doc', pcb]
    mp = os.path.join(outdir, 'written.json')
    bp = os.path.join(outdir, 'blocked.json')
    if not os.path.exists(mp):
        print('no written.json for', name)
        return 1
    with eda_lock(timeout=7200, tag='clean'):
        for rnd in range(rounds):
            print(f'=== clean {name} round {rnd}', flush=True)
            if not ensure_ctx(proj, pcb):
                print('  CTX LOST', flush=True)
                return 1
            mine = {}
            for m in jl(mp):
                mine[m['id']] = m
            dpath = os.path.join(outdir, f'drc_clean_{rnd}.json')
            run(['pcb', 'drc'] + common, out=dpath, timeout=3600)
            rows = rows_of(dpath)
            if rows is None:
                print('  drc unreadable', flush=True)
                continue
            pw, cle = summarise(rows)
            print(f'  drc: power-unconnected={sum(pw.values())} {dict(pw)} '
                  f'clearance={sum(cle.values())} {dict(cle)}', flush=True)
            kill, blocked = [], []
            for r in rows:
                if r['errorType'] == 'Connection Error':
                    # one of our own vias that DRC calls disconnected is dead
                    # copper (a stub into a pour void): remove it instead of
                    # leaving an orphan barrel on the plane
                    e = (r.get('explanation') or {}).get('errData') or {}
                    pid = e.get('obj1')
                    if pid in mine and mine[pid]['kind'] == 'via':
                        kill.append(pid)
                        blocked.append(dict(id=pid, net=mine[pid]['net'],
                                            x=mine[pid]['x'], y=mine[pid]['y'],
                                            kind='via'))
                    continue
                if r['errorType'] != 'Clearance Error':
                    continue
                e = (r.get('explanation') or {}).get('errData') or {}
                for k in ('obj1', 'obj2'):
                    pid = e.get(k)
                    if pid in mine:
                        kill.append(pid)
                        blocked.append(dict(id=pid, net=mine[pid]['net'],
                                            x=mine[pid]['x'], y=mine[pid]['y'],
                                            kind=mine[pid]['kind']))
            kill = list(dict.fromkeys(kill))
            if not kill:
                print('  nothing of ours violates -> done', flush=True)
                break
            vids = [i for i in kill if mine[i]['kind'] == 'via']
            tids = [i for i in kill if mine[i]['kind'] == 'track']
            if vids:
                rc, t = run(['pcb', 'via-delete', '--ids', ','.join(vids)] + common,
                            timeout=600)
                print(f'  via-delete {len(vids)} rc={rc}', flush=True)
            if tids:
                rc, t = run(['pcb', 'track-delete', '--ids', ','.join(tids)] + common,
                            timeout=600)
                print(f'  track-delete {len(tids)} rc={rc}', flush=True)
            for i in kill:
                mine.pop(i, None)
            json.dump(list(mine.values()), open(mp, 'w', encoding='utf-8'),
                      ensure_ascii=False)
            try:
                old = jl(bp) if os.path.exists(bp) else []
            except Exception:
                old = []
            json.dump(old + blocked, open(bp, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
            run(['pcb', 'pour-rebuild'] + common, timeout=2400)
            run(['pcb', 'save'] + common)
            run(['doc', 'reload'] + common, timeout=900)
    return 0


if __name__ == '__main__':
    sys.exit(main())
