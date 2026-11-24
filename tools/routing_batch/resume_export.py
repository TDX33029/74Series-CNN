#!/usr/bin/env python3
"""Resume step 2 from B03-8_MEMORY with the recovered window (READ-ONLY).

- Keeps the 9 already successful board records and their dump/DRC files untouched.
- Replaces the B03-8 DUMP ERROR and B04-1 STOP records with real results.
- Uses new W + --project 74CNN-BRD on every EDA command.
- Stops immediately (no auto-recovery) if the window changes / disconnects again.
"""
import os
import sys
import json
import time
import re
import collections
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, 'tools', 'routing_batch', 'data')
W = sys.argv[1] if len(sys.argv) > 1 else '7534c3d1-8438-475e-a0f2-387d801ab930'
OLD_W = 'e7b2005f-26c4-4011-9829-5bd5e2dabd1f'
PROJECT = '74CNN-BRD'
EXCLUDE_NETS = {'GND', '+5V', '+VLED'}
INDEX_PATH = os.path.join(DATA, 'board_index.json')

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def log(msg):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), msg), flush=True)


def run_cmd(args, timeout):
    try:
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout)
        return r.returncode, r.stdout or '', r.stderr or ''
    except subprocess.TimeoutExpired:
        return -99, '', 'TIMEOUT after %ss' % timeout
    except Exception as e:
        return -98, '', 'EXCEPTION %s' % e


def parse_json_loose(s):
    if not s or not s.strip():
        raise ValueError('empty output')
    return json.JSONDecoder().raw_decode(s.lstrip())[0]


def load_boards():
    with open(os.path.join(ROOT, 'BOARD_PROCESS_ORDER.json'), encoding='utf-8') as f:
        d = json.load(f)
    out, seen = [], set()
    for key in ('done', 'queue'):
        for e in d.get(key, []) or []:
            if not isinstance(e, dict) or 'board' not in e or 'pcb' not in e:
                continue
            b, p = str(e['board']).strip(), str(e['pcb']).strip()
            if b and p and b not in seen:
                seen.add(b)
                out.append({'board': b, 'pcb': p})
    return out


def health():
    rc, out, err = run_cmd(['easyeda', 'health'], 20)
    try:
        obj = parse_json_loose(out)
        raw = (obj.get('found') or {}).get('raw') or {}
        wins = [w.get('windowId') for w in (raw.get('windows') or []) if isinstance(w, dict)]
        return obj.get('status'), [w for w in wins if w]
    except Exception:
        wins = re.findall(r'"windowId"\s*:\s*"([^"]+)"', out or '')
        return ('found' if wins else None), wins


def valid_dump(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except Exception as e:
        return False, 'dump JSON unreadable: %s' % e
    if 'outline' not in d:
        return False, 'dump missing outline'
    key = 'components' if 'components' in d else ('comps' if 'comps' in d else None)
    if key is None:
        return False, 'dump missing components/comps'
    if d.get('outline') is None:
        return False, 'dump outline null (document not foreground?)'
    if not isinstance(d.get(key), list):
        return False, 'dump %s is not a list' % key
    return True, ''


def is_clearance_rule(rule):
    if not isinstance(rule, str):
        return False
    return 'clearance' in rule.lower() or '间距' in rule


def parse_drc(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        obj = parse_json_loose(f.read())
    if not isinstance(obj, dict):
        raise ValueError('DRC top-level is not an object')
    data = obj
    if 'violations' not in data and isinstance(obj.get('result'), dict):
        data = obj['result']
    violations = data.get('violations')
    if not isinstance(violations, list):
        violations = []
    ce = [r for r in violations if isinstance(r, dict) and r.get('rule') == 'Connection Error']
    nets = collections.Counter(str(r.get('net')) for r in ce)
    sig = {n: c for n, c in nets.items() if n not in EXCLUDE_NETS}
    clearance = sum(1 for r in violations if isinstance(r, dict) and is_clearance_rule(r.get('rule')))
    other = sum(1 for r in violations if isinstance(r, dict) and r.get('rule') != 'Connection Error'
                and not is_clearance_rule(r.get('rule')))
    return {
        'signal_unconnected': int(sum(sig.values())),
        'signal_nets': sorted(sig.keys()),
        'clearance': int(clearance),
        'other': int(other),
        'drc_passed': data.get('passed'),
        'nativeResult': data.get('nativeResult'),
        'drc_total': data.get('total'),
        'drc_counts': data.get('counts'),
    }


def write_index(index):
    tmp = INDEX_PATH + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    os.replace(tmp, INDEX_PATH)


def base_entry(b):
    return {
        'board': b['board'],
        'uuid': b['pcb'],
        'needs_route': False,
        'signal_unconnected': 0,
        'signal_nets': [],
        'clearance': 0,
        'other': 0,
        'drc_passed': None,
        'nativeResult': None,
        'dump': os.path.join(DATA, b['board'] + '.json').replace('\\', '/'),
        'drc': os.path.join(DATA, b['board'] + '_drc_before.json').replace('\\', '/'),
        'error': None,
    }


def main():
    boards = load_boards()
    with open(INDEX_PATH, encoding='utf-8') as f:
        index = json.load(f)
    if len(boards) != 47:
        log('ABORT: unexpected board count %d' % len(boards))
        return 2
    kept = [e for e in index['boards'] if e.get('error') is None]
    if len(kept) < 1 or len(kept) >= len(boards):
        log('ABORT: unexpected clean record count %d' % len(kept))
        return 2
    start = len(kept)  # first not-yet-successful board index
    index['boards'] = kept
    index['window'] = W
    index['previous_window'] = OLD_W
    index['resumed_at'] = int(time.time())
    write_index(index)
    log('resume: keeping %d successful records, processing boards[%d..%d] = %d boards, W=%s'
        % (len(kept), start, len(boards) - 1, len(boards) - start, W))

    consecutive_timeouts = 0
    for i in range(start, len(boards)):
        b = boards[i]
        name, pcb = b['board'], b['pcb']
        entry = base_entry(b)
        log('=== [%d/%d] %s (%s) ===' % (i + 1, len(boards), name, pcb))

        # health gate; STOP immediately on any window change/disconnect (no auto recovery)
        status, wins = health()
        if status != 'found' or W not in wins:
            time.sleep(3)
            status2, wins2 = health()
            log('health gate: #1 status=%s wins=%s | #2 status=%s wins=%s'
                % (status, wins, status2, wins2))
            if status2 == 'found' and W in wins2:
                log('health recovered on second check')
            else:
                entry['error'] = 'STOP: EDA disconnected/window changed; seen=%s (expected %s)' % (wins2 or wins, W)
                index['boards'].append(entry)
                write_index(index)
                log('STOP immediately: %s' % entry['error'])
                return 4

        dump_abs = os.path.join(DATA, name + '.json')
        dump_ok, reason = False, ''
        for attempt in (1, 2):
            rc, out, err = run_cmd(['easyeda', 'pcb', 'dump', '--include-copper',
                                    '--out', 'tools/routing_batch/data/%s.json' % name,
                                    '--window', W, '--project', PROJECT, '--doc', pcb], 180)
            log('dump attempt %d rc=%s out=%s' % (attempt, rc, (out or '').strip()[:180].replace('\n', ' | ')))
            if rc == -99:
                consecutive_timeouts += 1
            else:
                consecutive_timeouts = 0
            if rc == 0 and os.path.exists(dump_abs):
                dump_ok, reason = valid_dump(dump_abs)
                if dump_ok:
                    break
            reason = reason or ('rc=%s err=%s' % (rc, (err or '').strip()[:300]))
            reason = 'attempt%d: %s' % (attempt, reason)
            if attempt == 1:
                log('dump failed (%s); retrying once' % reason)
                reason = ''
        if not dump_ok:
            entry['error'] = 'DUMP ERROR: ' + reason
            index['boards'].append(entry)
            write_index(index)
            log('%s DUMP ERROR: %s' % (name, reason))
            if consecutive_timeouts >= 2:
                entry2 = base_entry(boards[i + 1]) if i + 1 < len(boards) else None
                if entry2:
                    entry2['error'] = 'STOP: repeated EDA timeouts'
                    index['boards'].append(entry2)
                write_index(index)
                log('STOP: repeated EDA timeouts')
                return 5
            continue

        drc_out = os.path.join(DATA, name + '_drc_before.json')
        drc_err = os.path.join(DATA, name + '_drc_before.err')
        rc, out, err = run_cmd(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120',
                                '--window', W, '--project', PROJECT, '--doc', pcb], 170)
        with open(drc_out, 'w', encoding='utf-8', errors='replace') as f:
            f.write(out)
        with open(drc_err, 'w', encoding='utf-8', errors='replace') as f:
            f.write(err)
        if rc == -99:
            consecutive_timeouts += 1
        else:
            consecutive_timeouts = 0
        log('drc rc=%s stdout_bytes=%d stderr=%s' % (rc, len(out), (err or '').strip()[:120].replace('\n', ' | ')))

        try:
            parsed = parse_drc(drc_out)
            entry.update(parsed)
            entry['needs_route'] = entry['signal_unconnected'] > 0
            log('%s -> needs_route=%s sig=%d nets=%d clr=%d other=%d passed=%s'
                % (name, entry['needs_route'], entry['signal_unconnected'], len(entry['signal_nets']),
                   entry['clearance'], entry['other'], entry['drc_passed']))
        except Exception as e:
            entry['error'] = 'DRC PARSE ERROR: %s (drc rc=%s)' % (e, rc)
            log('%s DRC PARSE ERROR: %s' % (name, e))

        index['boards'].append(entry)
        write_index(index)

        if consecutive_timeouts >= 2:
            entry2 = base_entry(boards[i + 1]) if i + 1 < len(boards) else None
            if entry2:
                entry2['error'] = 'STOP: repeated EDA timeouts'
                index['boards'].append(entry2)
            write_index(index)
            log('STOP: repeated EDA timeouts')
            return 5

    log('DONE: index now has %d boards -> %s' % (len(index['boards']), INDEX_PATH))
    return 0


if __name__ == '__main__':
    sys.exit(main())
