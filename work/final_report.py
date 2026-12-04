#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Final tally: per board routed/failed nets, power status, clearance.

Reads only artefacts the tools already wrote:
  plan_final.json + plan_final_verify.json     signal routing of record
  work/pours/<board>/drc*.json                 newest real DRC (post power work)
  work/fanout/<board>/plan_islands.json        island stitching plan

usage: final_report.py [--md out.md]
"""
import collections, glob, json, os, sys

POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def boards():
    out = []
    for mp in ('work/campaign_manifest.json',
               '.work_b04r_all_20261202/manifest_route.json'):
        if os.path.exists(mp):
            out += json.load(open(mp, encoding='utf-8'))
    return out


def newest_drc(name):
    d = os.path.join('work', 'pours', name)
    best, bt = None, -1
    for f in glob.glob(os.path.join(d, 'drc*.json')):
        t = os.path.getmtime(f)
        if t > bt:
            best, bt = f, t
    if not best:
        return None
    try:
        s = open(best, encoding='utf-8').read()
        doc, _ = json.JSONDecoder().raw_decode(s.lstrip())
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
    walk(doc.get('result') or {})
    pw = collections.Counter()
    cle = 0
    sig = collections.Counter()
    for r in rows:
        e = (r.get('explanation') or {}).get('errData') or {}
        if r['errorType'] == 'Connection Error':
            net = e.get('net') or '?'
            (pw if net in POWER else sig)[net] += 1
        elif r['errorType'] == 'Clearance Error':
            cle += 1
    return dict(power_unconnected=sum(pw.values()), power=dict(pw),
                clearance=cle, sig_unconnected=dict(sig), path=best)


def main():
    md = sys.argv[sys.argv.index('--md') + 1] if '--md' in sys.argv else None
    rows = []
    for b in boards():
        name = b['pcb_name']
        pf = os.path.join(b['outdir'], 'plan_final.json')
        if not os.path.exists(pf):
            rows.append((name, None, None, None, None, 'no plan'))
            continue
        pl = jl(pf)
        nets = [e for e in pl if e['net'] not in POWER]
        bad = [e['net'] for e in nets if e.get('failed') or not e.get('lines')]
        drc = newest_drc(name)
        islands = None
        ip = os.path.join('work', 'fanout', name, 'plan_islands.json')
        if os.path.exists(ip):
            try:
                pl2 = jl(ip)
                islands = (sum(1 for p in pl2 if p.get('via')),
                           sum(1 for p in pl2 if not p.get('via') and p.get('x') is not None),
                           sum(1 for p in pl2 if p.get('x') is None))
            except Exception:
                pass
        rows.append((name, len(nets), len(bad), drc, islands, ''))

    tot_nets = sum(r[1] or 0 for r in rows)
    tot_bad = sum(r[2] or 0 for r in rows)
    lines = []
    lines.append('| board | nets | unrouted | success | clearance | power pads open | islands via/bridge/todo |')
    lines.append('|---|---:|---:|---:|---:|---:|---|')
    done_boards = 0
    for name, n, bad, drc, islands, note in sorted(rows, key=lambda r: r[0]):
        if n is None:
            lines.append(f'| {name} | - | - | - | - | - | {note} |')
            continue
        ok = 100.0 * (1 - (bad or 0) / n) if n else 100.0
        cl = drc['clearance'] if drc else None
        pw = drc['power_unconnected'] if drc else None
        isl = f'{islands[0]}/{islands[1]}/{islands[2]}' if islands else '-'
        lines.append(f'| {name} | {n} | {bad} | {ok:.1f}% | '
                     f'{"?" if cl is None else cl} | {"?" if pw is None else pw} | {isl} |')
        if bad == 0 and cl == 0:
            done_boards += 1
    head = [f'boards: {len(rows)}',
            f'signal nets: {tot_nets}, unrouted: {tot_bad} '
            f'({100 * (1 - tot_bad / tot_nets):.1f}% routed)',
            f'boards fully complete (0 unrouted + 0 clearance): {done_boards}']
    out = '\n'.join(head) + '\n\n' + '\n'.join(lines)
    print(out)
    if md:
        open(md, 'w', encoding='utf-8').write(out + '\n')


if __name__ == '__main__':
    main()
