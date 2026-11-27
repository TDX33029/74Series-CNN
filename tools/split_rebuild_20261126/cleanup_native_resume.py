#!/usr/bin/env python3
"""Delete orphan docs via native API, auto taskkill+restart on connector stale.

Resumable via progress file. NEVER deletes a doc bound to a Board (we only pass
known orphan UUIDs). Restarts EDA only when the connector is dead.
"""
import argparse
import json
import os
import subprocess
import sys
import time

PROJ = '74CNN-BRD'
PROJ_UUID = '86c1d8c59be2462ebb49fab075a5c297'
EDA_EXE = r'C:\Program Files\lceda-pro\lceda-pro.exe'


def run(args, timeout=120):
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout)
        out = r.stdout.decode('utf-8', errors='replace')
        try:
            return json.loads(out[out.index('{'):out.rindex('}') + 1])
        except Exception:
            return None
    except Exception:
        return None


def windows():
    d = run(['easyeda', 'health'])
    if not d or d.get('status') != 'found':
        return []
    return d['found']['raw'].get('windows', [])


def cur_window():
    ws = windows()
    for x in ws:
        if (x.get('context') or {}).get('projectName') == PROJ:
            return x['windowId']
    return ws[0]['windowId'] if ws else None


def restart():
    print('RESTART: taskkill lceda-pro', flush=True)
    subprocess.run(['powershell', '-Command',
                    'Get-Process lceda-pro -ErrorAction SilentlyContinue | Stop-Process -Force'],
                   capture_output=True, timeout=60)
    time.sleep(5)
    subprocess.run(['powershell', '-Command', "Start-Process '%s'" % EDA_EXE],
                   capture_output=True, timeout=60)
    # wait for window + project
    for _ in range(30):
        time.sleep(5)
        w = cur_window()
        if w:
            break
    else:
        print('RESTART FAIL: no window', flush=True)
        return None
    # open project if needed
    for _ in range(20):
        d = run(['easyeda', 'board', 'list', '--project', PROJ, '--window', w])
        n = len(((d or {}).get('result') or {}).get('boards') or [])
        if n > 50:
            print('RESTART READY', w[:8], 'boards', n, flush=True)
            return w
        run(['easyeda', 'project', 'open', '--project-uuid', PROJ_UUID,
             '--allow-discard-unsaved', '--window', w], timeout=150)
        time.sleep(10)
    print('RESTART FAIL: boards not loaded', flush=True)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kind', choices=['pcb', 'sch'], required=True)
    ap.add_argument('--list', required=True)
    ap.add_argument('--progress', required=True)
    a = ap.parse_args()
    items = json.load(open(a.list, encoding='utf-8'))
    done = set(json.load(open(a.progress, encoding='utf-8'))) if os.path.exists(a.progress) else set()
    w = cur_window() or restart()
    if not w:
        sys.exit('no window')
    restarts = 0
    for i, (name, uuid) in enumerate(items, 1):
        if uuid in done:
            continue
        for attempt in range(4):
            if not cur_window():
                w = restart()
                restarts += 1
                if not w:
                    sys.exit('restart failed')
            w = cur_window()
            if a.kind == 'pcb':
                code = "return String(await eda.dmt_Pcb.deletePcb(%s));" % json.dumps(uuid)
            else:
                code = "return String(await eda.dmt_Schematic.deleteSchematicPage(%s));" % json.dumps(uuid)
            d = run(['easyeda', 'debug', 'exec', '--window', w, '--project', PROJ,
                     '--timeout', '30', '--code', code], timeout=90)
            val = ((d or {}).get('result') or {}).get('value') if d and d.get('ok') else None
            if str(val).strip() == 'true':
                done.add(uuid)
                json.dump(sorted(done), open(a.progress, 'w', encoding='utf-8'), indent=1)
                print('[%d/%d] deleted %s' % (i, len(items), name), flush=True)
                break
            print('  retry %d %s (%s)' % (attempt + 1, name, str(val)[:20]), flush=True)
            time.sleep(3)
            w = restart()
            restarts += 1
        else:
            print('GIVE UP', name, uuid, flush=True)
            sys.exit(5)
        time.sleep(0.6)
    print('DONE', a.kind, len(done), '/', len(items), 'restarts', restarts, flush=True)


if __name__ == '__main__':
    main()
