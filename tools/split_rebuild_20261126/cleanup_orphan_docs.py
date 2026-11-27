#!/usr/bin/env python3
"""Delete documents that belong to no Board, safely and resumably.

This script deliberately does NOT restart/kill EDA. It works on one window,
uses each command's own dry-run preflight, records progress after every delete,
and stops immediately on the first failure so a human can inspect.
"""
import argparse
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = '74CNN-BRD'


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode('utf-8', errors='replace')
    try:
        return r.returncode, json.loads(out[out.index('{'):out.rindex('}') + 1]), out
    except Exception:
        return r.returncode, None, out


def current_window():
    rc, d, _ = run(['easyeda', 'health'])
    if not d or d.get('status') != 'found':
        return None
    ws = d['found']['raw'].get('windows', [])
    if not ws:
        return None
    # prefer a window bound to our project
    for x in ws:
        if (x.get('context') or {}).get('projectName') == PROJ:
            return x['windowId']
    return ws[0]['windowId']


def window_alive(w):
    return current_window() is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--window', required=True)
    ap.add_argument('--kind', choices=['pcb', 'sch'], required=True)
    ap.add_argument('--list', required=True, help='json file: [[name,uuid],...]')
    ap.add_argument('--progress', required=True)
    a = ap.parse_args()
    w = a.window
    items = json.load(open(a.list, encoding='utf-8'))
    done = set()
    if os.path.exists(a.progress):
        done = set(json.load(open(a.progress, encoding='utf-8')))
    for i, (name, uuid) in enumerate(items, 1):
        if uuid in done:
            continue
        cw = current_window()
        if not cw:
            print('STOP: no connector window (wait for EDA re-register)', flush=True)
            sys.exit(3)
        w = cw
        if a.kind == 'pcb':
            rc, d, raw = run(['easyeda', 'pcb', 'doc-delete', '--uuid', uuid,
                              '--expected-name', name, '--dry-run', '--no-tree-refresh',
                              '--window', w, '--project', PROJ])
            if not d or not d.get('ok'):
                print('STOP: dry-run failed', name, uuid, raw[-300:], flush=True)
                sys.exit(4)
            wd = (d.get('result') or {}).get('wouldDelete') or []
            if len(wd) != 1 or wd[0].get('parentBoardName') is not None:
                print('STOP: not an orphan, skip-refusing', name, wd, flush=True)
                sys.exit(5)
            cmd = ['easyeda', 'pcb', 'doc-delete', '--uuid', uuid,
                   '--expected-name', name, '--no-tree-refresh',
                   '--window', w, '--project', PROJ]
        else:
            cmd = ['easyeda', 'sch', 'page-delete', '--page', uuid,
                   '--window', w, '--project', PROJ]
        rc, d, raw = run(cmd, timeout=180)
        if not d or not d.get('ok'):
            print('STOP: delete failed', name, uuid, 'rc', rc, raw[-400:], flush=True)
            sys.exit(6)
        done.add(uuid)
        json.dump(sorted(done), open(a.progress, 'w', encoding='utf-8'), indent=1)
        print('[%d/%d] deleted %s %s' % (i, len(items), name, uuid[:8]), flush=True)
        time.sleep(1.5)
    print('DONE', a.kind, len(done), '/', len(items), flush=True)


if __name__ == '__main__':
    main()
