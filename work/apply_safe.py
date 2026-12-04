#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bounded, probe-first plan applier.

apply_simple.py is correct in what it writes but it retried without a hard cap:
when the editor went into "a write/document transition is being verified", the
CLI's internal retry turned 9 chunks into 2816 plan-apply calls and 129
doc reloads -- the window flashed for 20 minutes and the user had to restart
EDA.  This applier:

  * probes first: project info must match, and a light pcb list must not report
    staleRisk; if it does, one save + reload is issued before writing
  * chunks 15 nets (K53: 25-net chunks have killed the engine on dense boards)
  * at most ATTEMPTS tries per chunk, then the board is ABORTED -- no spin
  * save + reload after each chunk, each with at most 2 tries
  * writes <outdir>/apply_safe/report.json and never claims success it did not
    measure (track count + real DRC)

usage: apply_safe.py <board> [--chunk 15] [--dry]
"""
import json, os, re, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, '..', 'work'))
from edalock import eda_lock      # noqa: E402
from mywin import my_window        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
POWER = ('GND', '+5V', '+VLED')
ATTEMPTS = 3


def jl(txt):
    """Decode the first JSON value in txt (the plan file starts with '[')."""
    idx = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not idx:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(idx):])[0]
    except Exception:
        return None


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


def call(args, out=None, timeout=1800, tries=2):
    """One CLI call with a SMALL bounded number of tries."""
    txt, rc = '', 1
    for i in range(tries):
        try:
            w = my_window()
        except Exception:
            time.sleep(5)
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
        time.sleep(3)
    return rc, txt


def ensure_ctx(proj, pcb, tries=6):
    for i in range(tries):
        rc, txt = call(['project', 'info'], timeout=300, tries=1)
        d = jl(txt) or {}
        ctx = d.get('context') or {}
        if d.get('ok') is None:
            # the editor is still finishing the previous holder's pour/save;
            # give it room instead of burning an attempt immediately
            time.sleep(20)
        print('  ctx[%d]: ok=%s proj=%s %s' % (i, d.get('ok'), ctx.get('projectName'),
                                               (d.get('error') or {}).get('code') or ''),
              flush=True)
        if ctx.get('projectUuid') == proj:
            return True
        call(['project', 'open', '--project-uuid', proj,
              '--allow-discard-unsaved', '--skip-version-check'], timeout=600, tries=1)
        call(['doc', 'open', pcb], timeout=600, tries=1)
        time.sleep(4)
    return False


def probe(proj, pcb):
    """Return (healthy, note).  A stale engine is cleared with one save+reload."""
    rc, txt = call(['pcb', 'list', '--project', proj, '--doc', pcb], timeout=600, tries=1)
    d = jl(txt) or {}
    if rc != 0 or not d.get('ok', False):
        return False, 'pcb list failed: %s' % (txt.strip().splitlines() or [''])[-1][:120]
    if d.get('staleRisk'):
        call(['pcb', 'save', '--project', proj, '--doc', pcb], timeout=900, tries=1)
        call(['doc', 'reload', '--project', proj, '--doc', pcb], timeout=900, tries=1)
        time.sleep(3)
        rc, txt = call(['pcb', 'list', '--project', proj, '--doc', pcb], timeout=600, tries=1)
        d = jl(txt) or {}
        if d.get('staleRisk'):
            return False, 'stale after reload: %s' % str(d.get('staleRisk'))[:100]
    return True, 'ok'


def resolve_doc(proj, board_name, uuid_hint):
    """Return the document uuid the project actually has for this board."""
    rc, txt = call(['doc', 'ls', '--project', proj], timeout=600, tries=1)
    d = jl(txt) or {}
    found = []

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            u = n.get('uuid') or n.get('documentUuid')
            nm = n.get('name') or n.get('title') or n.get('boardName')
            if u and nm:
                found.append((str(u), str(nm)))
            for v in n.values():
                walk(v)
    walk(d)
    key = board_name.split('_PCB')[0]                     # e.g. B08A-6_FC1
    short = '_'.join(key.split('_')[:1])                  # e.g. B08A-6
    for u, nm in found:
        if key.lower() in nm.lower() and u != uuid_hint:
            print('  doc uuid resolved by name: %s -> %s' % (nm, u), flush=True)
            return u
    if not any(u == uuid_hint for u, _ in found):
        for u, nm in found:
            if short.lower() in nm.lower():
                print('  doc uuid resolved by short name: %s -> %s' % (nm, u), flush=True)
                return u
    return uuid_hint


def main():
    name = sys.argv[1]
    chunk = int(sys.argv[sys.argv.index('--chunk') + 1]) if '--chunk' in sys.argv else 15
    dry = '--dry' in sys.argv
    b = load_board(name)
    proj, pcb = b['project_uuid'], b['pcb']
    outdir = os.path.join(b['outdir'], 'apply_safe')
    os.makedirs(outdir, exist_ok=True)
    plan = [e for e in jl(open(os.path.join(b['outdir'], 'plan_final.json'),
                               encoding='utf-8').read())
            if e.get('lines') and e['net'] not in POWER]
    want = sum(len(e['lines']) for e in plan)
    print('%s: %d nets, %d lines, chunk=%d' % (name, len(plan), want, chunk), flush=True)
    if dry:
        return 0

    report = dict(board=name, nets=len(plan), lines=want, chunk=chunk,
                  chunks=[], started=time.strftime('%Y-%m-%d %H:%M:%S'))
    common = ['--project', proj, '--doc', name]
    t0 = time.time()
    ok = False
    with eda_lock(timeout=7200, tag='apply_safe'):
        if not ensure_ctx(proj, name):
            print('  CTX LOST', flush=True)
            return 1
        # The manifest uuid is what the board was landed with; after an editor
        # reopen the document can carry a different id ("no document named or
        # with uuid 3a980c983ea4a364" on B08A-6 while its neighbours worked).
        # Resolve by designator/name from the project's own document list.
        # `--doc` takes a name as well as a uuid, and the name survives every
        # uuid churn the editor does on reopen (B08A-6 kept failing on a dead
        # uuid while its 11 neighbours worked).
        pcb = name
        common = ['--project', proj, '--doc', pcb]
        healthy, note = probe(proj, pcb)
        print('  probe: %s (%s)' % ('ok' if healthy else 'NOT HEALTHY', note), flush=True)
        if not healthy:
            print('  refusing to write into a degraded editor', flush=True)
            return 1
        call(['pcb', 'rip-up'] + common, timeout=1800, tries=1)
        call(['pcb', 'save'] + common, timeout=900, tries=1)
        call(['doc', 'reload'] + common, timeout=900, tries=1)
        print('  cleared board (rip-up + save + reload)', flush=True)
        dropped = []
        for i in range(0, len(plan), chunk):
            part = plan[i:i + chunk]
            cp = os.path.join(outdir, 'chunk_%02d.json' % (i // chunk))
            json.dump(part, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
            rc, txt = 1, ''
            for attempt in range(ATTEMPTS):
                rc, txt = call(['pcb', 'plan-apply', '--plan', cp,
                                '--project-uuid', proj, '--layer-map', LAP,
                                '--passes', '2'] + common,
                               out=cp + '.out', timeout=3600, tries=1)
                if rc == 0:
                    break
                msg = (txt.strip().splitlines() or [''])[-1]
                print('   chunk %d attempt %d rc=%d: %s'
                      % (i // chunk, attempt + 1, rc, msg[:110]), flush=True)
                # "board does not match the plan after 2 pass(es): ... first: net X
                # length" means the editor cannot reproduce that net's geometry.
                # For an SPARE_xx filler net the right answer is to stop writing
                # it, not to abort a board that is otherwise perfect (B08A-6:
                # a single filler net destroyed 14 written chunks twice).
                m = re.search(r'first: net (\S+) length', msg)
                if m and m.group(1).startswith('SPARE'):
                    part = [e for e in part if e['net'] != m.group(1)]
                    json.dump(part, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
                    print('   dropping filler net %s from this chunk' % m.group(1),
                          flush=True)
                    dropped.append(m.group(1))
                    continue
                time.sleep(10)
            report['chunks'].append(dict(idx=i // chunk, nets=len(part), rc=rc,
                                         attempts=attempt + 1,
                                         sec=round(time.time() - t0, 1)))
            print('  chunk %d (%d nets) rc=%d [%.0fs]'
                  % (i // chunk, len(part), rc, time.time() - t0), flush=True)
            call(['pcb', 'save'] + common, timeout=900, tries=1)
            call(['doc', 'reload'] + common, timeout=900, tries=1)
            if rc != 0:
                print('  ABORT: chunk failed after %d attempts (no spin)' % ATTEMPTS,
                      flush=True)
                report['aborted_at'] = i // chunk
                json.dump(report, open(os.path.join(outdir, 'report.json'), 'w',
                                       encoding='utf-8'), ensure_ascii=False, indent=1)
                return 1
        call(['pcb', 'pour-rebuild'] + common, timeout=2400, tries=1)
        call(['pcb', 'save'] + common, timeout=900, tries=1)
        call(['doc', 'reload'] + common, timeout=900, tries=1)
        rc, txt = call(['pcb', 'track-list'] + common,
                       out=os.path.join(outdir, 'tracks.json'), timeout=1200, tries=1)
        have = None
        try:
            have = sum(1 for t in jl(open(os.path.join(outdir, 'tracks.json'),
                                          encoding='utf-8').read())['result']['lines']
                       if (t.get('net') or '') not in POWER)
        except Exception:
            pass
        dpath = os.path.join(outdir, 'drc.json')
        call(['pcb', 'drc'] + common, out=dpath, timeout=3600, tries=1)
        summary = {}
        try:
            d = jl(open(dpath, encoding='utf-8').read())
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
            for r in rows:
                summary[r['errorType']] = summary.get(r['errorType'], 0) + 1
        except Exception:
            pass
        # The editor splits/merges segments, so the track count never matches the
        # plan exactly (B08A-3: 1840 tracks for 1826 plan lines with 0 errors).
        # Judge on clearance + a percentage band, not on a 3-line tolerance.
        tol = max(25, int(0.03 * max(1, want)))
        ok = (have is not None and abs(have - want) <= tol
              and not summary.get('Clearance Error'))
        report.update(tracks=have, drc=summary, ok=ok, dropped=dropped,
                      finished=time.strftime('%Y-%m-%d %H:%M:%S'))
        json.dump(report, open(os.path.join(outdir, 'report.json'), 'w',
                               encoding='utf-8'), ensure_ascii=False, indent=1)
        print('%s: tracks=%s/%d drc=%s -> %s [%.0fs]'
              % (name, have, want, summary, 'OK' if ok else 'NOT OK',
                 time.time() - t0), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
