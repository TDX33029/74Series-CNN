#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply all ready boards of one project, switching project as rarely as possible.

usage: apply_project.py [--project <uuid>] [--chunk 15] [--max-boards N]
Without --project it walks the manifest order.
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
MAN = json.load(open(os.path.join(BASE, 'boards_manifest.json'), encoding='utf-8'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def summary_ok(b):
    p = os.path.join(b['outdir'], 'apply_apply_summary.json')
    if not os.path.exists(p):
        return False
    try:
        d = json.load(open(p, encoding='utf-8'))
        return isinstance(d.get('tracks'), int) and d['tracks'] > 0
    except Exception:
        return False


def main():
    chunk = 15
    only_proj = None
    maxb = 99
    for i, a in enumerate(sys.argv):
        if a == '--project':
            only_proj = sys.argv[i + 1]
        if a == '--chunk':
            chunk = int(sys.argv[i + 1])
        if a == '--max-boards':
            maxb = int(sys.argv[i + 1])
    done = 0
    projects = []
    for b in MAN:
        if b['project_uuid'] not in [p['uuid'] for p in projects]:
            projects.append({'uuid': b['project_uuid'], 'group': b['group']})
    for pr in projects:
        if only_proj and pr['uuid'] != only_proj:
            continue
        boards = [b for b in MAN if b['project_uuid'] == pr['uuid']]
        todo = []
        for b in boards:
            sp = os.path.join(b['outdir'], 'route_summary.json')
            if not os.path.exists(os.path.join(b['outdir'], 'plan_final.json')) or summary_ok(b):
                continue
            try:
                rs = json.load(open(sp, encoding='utf-8'))
                errs = rs.get('errors')
                nfail = len(rs.get('failed_nets') or [])
            except Exception:
                errs, nfail = None, 0
            if errs != 0:
                print(f'  SKIP {b["pcb_name"]}: verify errors={errs} (needs repair)', flush=True)
                continue
            # A budget-cut pass can emit a plan with zero clearance errors but
            # dozens of never-attempted nets; writing that would silently leave
            # the board half routed.
            if nfail > 8:
                print(f'  SKIP {b["pcb_name"]}: {nfail} unrouted nets (needs reroute)',
                      flush=True)
                continue
            todo.append(b)
        if not todo:
            continue
        print(f'=== {pr["group"]} {pr["uuid"]} ready={len(todo)}', flush=True)
        for b in todo:
            if done >= maxb:
                print('APPLYPROJDONE', flush=True)
                return
            plan = os.path.join(b['outdir'], 'plan_final.json')
            tag = os.path.join(b['outdir'], 'apply')
            try:
                n = len(json.load(open(plan, encoding='utf-8')))
            except Exception:
                n = 0
            ch = 20 if n <= 100 else chunk
            cmd = [sys.executable, '-u', os.path.join(BASE, 'apply_plan.py'), 'auto',
                   pr['uuid'], b['pcb'], plan, str(ch), tag]
            r = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', env=ENV)
            tail = '\n'.join((r.stdout or '').strip().splitlines()[-4:])
            print(f'[{b["pcb_name"]}] rc={r.returncode}\n{tail}', flush=True)
            if summary_ok(b):
                done += 1
    print('APPLYPROJDONE', flush=True)


if __name__ == '__main__':
    main()
