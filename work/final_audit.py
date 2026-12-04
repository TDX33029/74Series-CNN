#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Per-board end-state audit: real DRC + copper count, judged by the editor.

The user's summary has to be measured, not asserted: for every board it records
  * clearance errors            (must be 0)
  * connection errors split by net -- power nets are F1's pour work, any signal
    net in that list is a真 gap (K58)
  * tracks on the board vs lines in the plan
Deliberately serial: one document at a time, never while another writer runs.

usage: final_audit.py [--boards "A,B"] [--out work/audit.json]
"""
import json, os, re, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POWER = {'GND', '+5V', '+VLED'}
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


def jl(txt):
    i = txt.find('{')
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def run(args, timeout=1800, tries=2):
    last = ''
    for _ in range(tries):
        try:
            w = my_window()
        except Exception:
            time.sleep(10)
            continue
        try:
            r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', env=ENV,
                               timeout=timeout)
        except subprocess.TimeoutExpired as e:
            last = (e.stdout or '') + 'TIMEOUT'
            continue
        last = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            return 0, last
        time.sleep(5)
    return 1, last


def rows_of(doc):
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
    return rows


def audit(name, b):
    proj, pcb = b['project_uuid'], b['pcb']
    common = ['--project', proj, '--doc', pcb]
    rec = {'board': name}
    rc, txt = run(['project', 'info'], timeout=300)
    d = jl(txt) or {}
    if (d.get('context') or {}).get('projectUuid') != proj:
        run(['project', 'open', '--project-uuid', proj,
             '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
        run(['doc', 'open', pcb, '--project', proj], timeout=600)
    rc, txt = run(['pcb', 'drc'] + common, timeout=3600)
    doc = jl(txt) or {}
    if doc.get('ok') is False:
        rec['result'] = 'drc-unavailable: %s' % str(doc.get('error'))[:120]
        return rec
    rows = rows_of(doc)
    clr = [r for r in rows if r.get('errorType') == 'Clearance Error']
    conn = [r for r in rows if 'onnection' in str(r.get('errorType'))]
    nets, dup = {}, 0
    for r in conn:
        e = (r.get('explanation') or {}).get('errData') or {}
        n = e.get('net') or ''
        if not n:
            dup += 1
            continue
        nets[n] = nets.get(n, 0) + 1
    power = {n: c for n, c in nets.items() if n in POWER}
    signal = {n: c for n, c in nets.items() if n not in POWER}
    rc, txt = run(['pcb', 'track-list'] + common, timeout=1800)
    d = jl(txt) or {}
    lines = ((d.get('result') or {}).get('lines') or [])
    sig_tracks = sum(1 for t in lines if (t.get('net') or '') not in POWER)
    try:
        pl = json.load(open(os.path.join(b['outdir'], 'plan_final.json'), encoding='utf-8'))
        plan_sig = sum(len(e.get('lines') or []) for e in pl
                       if e['net'] not in POWER and (e.get('lines') or []))
        plan_nets = len([e for e in pl if e['net'] not in POWER and not e['net'].startswith('SPARE')])
        plan_failed = len([e for e in pl if e['net'] not in POWER
                           and not e['net'].startswith('SPARE')
                           and (e.get('failed') or not e.get('lines'))])
    except Exception:
        plan_sig = plan_nets = plan_failed = None
    rec.update(clearance=len(clr), conn_power=sum(power.values()),
               conn_signal=sum(signal.values()), signal_nets_unconnected=sorted(signal)[:12],
               tracks=sig_tracks, plan_lines=plan_sig, plan_nets=plan_nets,
               plan_failed=plan_failed)
    rec['result'] = ('CLEAN' if not clr and not signal else
                     ('CLEARANCE-ERR' if clr else 'SIGNAL-OPEN'))
    return rec


def main():
    man = {}
    for mp in MANIFESTS:
        try:
            for b in json.load(open(mp, encoding='utf-8')):
                man[b['pcb_name']] = b
        except Exception:
            pass
    only = None
    if '--boards' in sys.argv:
        only = [x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')]
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'work/audit.json'
    names = only or sorted(man)
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'boards': []}
    with eda_lock(timeout=8 * 3600, tag='audit'):
        for n in names:
            if n not in man:
                print('%s: unknown' % n, flush=True)
                continue
            rec = audit(n, man[n])
            rep['boards'].append(rec)
            print('%-22s %-14s clr=%-2s conn_pw=%-3s conn_sig=%-3s tracks=%s/%s'
                  % (n, rec.get('result'), rec.get('clearance'), rec.get('conn_power'),
                     rec.get('conn_signal'), rec.get('tracks'), rec.get('plan_lines')),
                  flush=True)
            json.dump(rep, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = [b for b in rep['boards'] if b.get('result') == 'CLEAN']
    print('audited %d boards, CLEAN %d' % (len(rep['boards']), len(ok)), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
