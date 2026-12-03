#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-screen status of the B05R~B10R routing / apply pipeline."""
import json, os, glob, time, collections, subprocess

B = '.work_b05r_route_20261202'
MAN = json.load(open(os.path.join(B, 'boards_manifest.json'), encoding='utf-8'))


def rd(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def drc_counts(p):
    if not os.path.exists(p):
        return None
    try:
        s = open(p, encoding='utf-8').read()
        i = s.find('{')
        d = json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception:
        return 'unparsed'
    c = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                c[n['errorType']] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return c


def live_boards():
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\""
                            " | ForEach-Object { $_.CommandLine }"],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=60)
        txt = r.stdout or ''
    except Exception:
        return set()
    live = set()
    for line in txt.splitlines():
        if 'route_board.py' not in line:
            continue
        for tok in line.replace(chr(92), '/').split():
            if '/out/' in tok:
                live.add(os.path.basename(tok))
    return live


LIVE = live_boards()
rows = []
for b in MAN:
    d = b['outdir']
    name = b['pcb_name']
    rs = rd(os.path.join(d, 'route_summary.json'))
    ap = rd(os.path.join(d, 'apply_apply_summary.json'))
    routed = 'routing' if os.path.exists(os.path.join(d, 'route_summary.json')) is False else ''
    if rs is None:
        # is it being routed right now?
        log = os.path.join(B, 'out', os.path.basename(d) + '.log')
        state = 'routing' if os.path.basename(d) in LIVE else 'pending'
        rows.append((name, state, '', '', '', ''))
        continue
    errs = rs.get('errors')
    fnet = len(rs.get('failed_nets') or [])
    tr = ap.get('tracks') if ap else None
    drc = ap.get('drc') if ap else None
    if isinstance(drc, dict):
        drc_s = f"C{drc.get('Clearance Error', 0)}/X{drc.get('Connection Error', 0)}"
    else:
        drc_s = '-'
    rows.append((name, 'planned', f'err{errs}', f'f{fnet}',
                 f'tr{tr}' if tr else '-', drc_s))

print(f'{"board":34s} {"state":8s} {"verify":6s} {"fail":5s} {"tracks":7s} {"drc":10s}')
for r in rows:
    print(f'{r[0]:34s} {r[1]:8s} {r[2]:6s} {r[3]:5s} {r[4]:7s} {r[5]:10s}')
n_plan = sum(1 for r in rows if r[1] == 'planned')
n_apply = sum(1 for r in rows if r[4].startswith('tr'))
print(f'\ntotal {len(rows)}  planned {n_plan}  applied {n_apply}  '
      f'routing {sum(1 for r in rows if r[1] == "routing")}')
