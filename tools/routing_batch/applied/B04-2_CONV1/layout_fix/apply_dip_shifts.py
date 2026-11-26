#!/usr/bin/env python3
"""Apply the DIP column-shift plan to B04-2_CONV1 (one board only).

- reads tools/routing_batch/plans/B04-2_CONV1/dip_shifts.json
- skips entries with dx == 0 (J20302 is fixed, must not move)
- sorts by col ascending, then designator
- one `easyeda pcb modify` per part with patch passed as argv JSON (no shell quoting)
- after each move, re-reads the part from `easyeda pcb list --include-bbox` and
  asserts the anchor x/y match the target within TOL
- writes a per-part journal JSON + a final verify dump

Run:  python -I apply_dip_shifts.py [--dry]
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '82798c43-57a2-405b-922c-949f14824c55'
PU = '86c1d8c59be2462ebb49fab075a5c297'
DOC = '1595c28f09776867'
BOARD = 'B04-2_CONV1'
WORK = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD, 'layout_fix')
SHIFTS = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', BOARD, 'dip_shifts.json')
TOL = 0.5
COMMON = ['--project', '74CNN-BRD', '--doc', DOC, '--window', W]


def run(args, timeout=300):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout)
    return p.returncode, p.stdout or '', p.stderr or ''


def jload(text):
    i, j = text.find('{'), text.rfind('}')
    if i < 0 or j < 0:
        return None
    try:
        return json.loads(text[i:j + 1])
    except Exception:
        return None


def read_part(pid):
    """Read the live anchor of one part via pcb list --include-bbox."""
    c, o, e = run(['easyeda', 'pcb', 'list', '--include-bbox'] + COMMON, 300)
    d = jload(o)
    if not d:
        return None
    items = ((d.get('result') or {}).get('components')
             or d.get('components') or [])
    for it in items:
        if it.get('primitiveId') == pid:
            return it
    return None


def main():
    dry = '--dry' in sys.argv
    shifts = json.load(open(SHIFTS, encoding='utf-8'))
    work = [s for s in shifts if abs(float(s.get('dx') or 0)) > 0.001]
    work.sort(key=lambda s: (s.get('col') or 0, s.get('ref') or ''))
    skipped = [s['ref'] for s in shifts if abs(float(s.get('dx') or 0)) <= 0.001]
    print('plan entries=%d to_move=%d skipped(dx=0)=%s' % (len(shifts), len(work), skipped), flush=True)

    journal = {'board': BOARD, 'window': W, 'doc': DOC,
               'startedAt': datetime.datetime.now().isoformat(),
               'skipped_no_move': skipped, 'moves': []}

    for s in work:
        ref, pid = s['ref'], s['pid']
        tx, ty = float(s['x']), float(s['y'])
        rec = {'ref': ref, 'pid': pid, 'target': [tx, ty], 'col': s.get('col')}
        patch = json.dumps({'x': tx, 'y': ty})
        if dry:
            rec['dry'] = True
            journal['moves'].append(rec)
            print('[DRY] %s -> %s' % (ref, patch), flush=True)
            continue
        cmd = ['easyeda', 'pcb', 'modify', '--id', pid, '--patch', patch] + COMMON
        c, o, e = run(cmd, 600)
        res = jload(o) or {}
        part = ((res.get('result') or {}).get('component')
                or (res.get('result') or {}).get('componentReadback') or {})
        rec['exit'] = c
        rec['verified'] = (res.get('result') or {}).get('verified')
        rec['applied'] = [part.get('x'), part.get('y')]
        rec['stdout_tail'] = o[-600:]
        rec['stderr_tail'] = e[-600:]
        # independent readback
        live = read_part(pid)
        if live:
            rec['readback'] = [live.get('x'), live.get('y')]
            lx, ly = float(live.get('x')), float(live.get('y'))
        else:
            rec['readback'] = None
            lx = ly = None
        ok = (c == 0 and rec.get('verified') is True and lx is not None
              and abs(lx - tx) <= TOL and abs(ly - ty) <= TOL)
        rec['ok'] = ok
        journal['moves'].append(rec)
        with open(os.path.join(WORK, '_move_journal.json'), 'w', encoding='utf-8') as f:
            json.dump(journal, f, ensure_ascii=False, indent=2)
        print('%-7s target=(%.3f,%.3f) applied=%s readback=%s ok=%s' %
              (ref, tx, ty, rec.get('applied'), rec.get('readback'), ok), flush=True)
        if not ok:
            journal['failedAt'] = ref
            with open(os.path.join(WORK, '_move_journal.json'), 'w', encoding='utf-8') as f:
                json.dump(journal, f, ensure_ascii=False, indent=2)
            print('STOP: %s move not verified' % ref, flush=True)
            sys.exit(3)

    journal['finishedAt'] = datetime.datetime.now().isoformat()
    journal['moved'] = len([m for m in journal['moves'] if m.get('ok')])
    with open(os.path.join(WORK, '_move_journal.json'), 'w', encoding='utf-8') as f:
        json.dump(journal, f, ensure_ascii=False, indent=2)
    print('DONE moved=%d (journal _move_journal.json)' % journal['moved'], flush=True)


if __name__ == '__main__':
    main()
