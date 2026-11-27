#!/usr/bin/env python3
"""Delete orphan PCB docs / schematic pages via native eda.dmt_* APIs.

Uses debug.exec_js -> eda.dmt_Pcb.deletePcb / eda.dmt_Schematic.deleteSchematicPage
which do NOT trigger the whole-page reload that kills the connector session.
One document at a time, progress recorded, stops on first failure. Never kills EDA.
"""
import argparse
import json
import os
import subprocess
import sys
import time

PROJ = '74CNN-BRD'
UA = 'tools/split_rebuild_20261126'


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode('utf-8', errors='replace')
    try:
        return r.returncode, json.loads(out[out.index('{'):out.rindex('}') + 1]), out
    except Exception:
        return r.returncode, None, out


def cur_window():
    rc, d, _ = run(['easyeda', 'health'])
    if not d or d.get('status') != 'found':
        return None
    ws = d['found']['raw'].get('windows', [])
    for x in ws:
        if (x.get('context') or {}).get('projectName') == PROJ:
            return x['windowId']
    return ws[0]['windowId'] if ws else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kind', choices=['pcb', 'sch'], required=True)
    ap.add_argument('--list', required=True, help='json [[name,uuid],...]')
    ap.add_argument('--progress', required=True)
    a = ap.parse_args()
    items = json.load(open(a.list, encoding='utf-8'))
    done = set(json.load(open(a.progress, encoding='utf-8'))) if os.path.exists(a.progress) else set()
    for i, (name, uuid) in enumerate(items, 1):
        if uuid in done:
            continue
        w = cur_window()
        if not w:
            print('STOP: no window', flush=True)
            sys.exit(3)
        if a.kind == 'pcb':
            code = "return String(await eda.dmt_Pcb.deletePcb(%s));" % json.dumps(uuid)
        else:
            code = "return String(await eda.dmt_Schematic.deleteSchematicPage(%s));" % json.dumps(uuid)
        rc, d, raw = run(['easyeda', 'debug', 'exec', '--window', w, '--project', PROJ,
                          '--timeout', '30', '--code', code], timeout=90)
        val = ((d or {}).get('result') or {}).get('value') if d and d.get('ok') else None
        if str(val).strip() != 'true':
            print('STOP: delete failed', name, uuid, 'val', val, raw[-300:], flush=True)
            sys.exit(4)
        done.add(uuid)
        json.dump(sorted(done), open(a.progress, 'w', encoding='utf-8'), indent=1)
        print('[%d/%d] deleted %s %s' % (i, len(items), name, uuid[:8]), flush=True)
        time.sleep(0.8)
    print('DONE', a.kind, len(done), '/', len(items), flush=True)


if __name__ == '__main__':
    main()
