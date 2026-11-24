#!/usr/bin/env python3
"""Step 2 EDA export + diagnostic (READ-ONLY).

For every board in BOARD_PROCESS_ORDER.json (done + queue arrays only):
  1) easyeda pcb dump --include-copper --out <board>.json --window W --doc <pcb>
     (retry once on failure / missing outline or comps)
  2) easyeda pcb drc --json --timeout 120 --window W --doc <pcb>
     (raw stdout/stderr saved regardless of exit status)
  3) parse DRC, build tools/routing_batch/data/board_index.json incrementally

No board modifications, no save, no routing.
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
W = '571542ee-c3b1-4dc3-9187-7d6cabe0963e'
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
    """Decode the first JSON value, tolerating trailing CLI log lines."""
    if not s or not s.strip():
        raise ValueError('empty output')
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(s.lstrip())
    return obj


def load_boards():
    with open(os.path.join(ROOT, 'BOARD_PROCESS_ORDER.json'), encoding='utf-8') as f:
        d = json.load(f)
    out, seen = [], set()
    for key in ('done', 'queue'):
        for e in d.get(key, []) or []:
            if not isinstance(e, dict):
                continue
            if 'board' not in e or 'pcb' not in e:
                continue
            b, p = str(e['board']).strip(), str(e['pcb']).strip()
            if not b or not p or b in seen:
                continue
            seen.add(b)
            out.append({'board': b, 'pcb': p, 'src': key})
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
    # Current CLI emits "components"; older fixtures emit "comps".
    comps_key = 'components' if 'components' in d else ('comps' if 'comps' in d else None)
    if comps_key is None:
        return False, 'dump missing components/comps'
    if d.get('outline') is None:
        return False, 'dump outline is null (document not foreground?)'
    if not isinstance(d.get(comps_key), list):
        return False, 'dump %s is not a list' % comps_key
    return True, ''


def is_clearance_rule(rule):
    if not isinstance(rule, str):
        return False
    low = rule.lower()
    return ('clearance' in low) or ('间距' in rule)


def parse_drc(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        s = f.read()
    obj = parse_json_loose(s)
    if not isinstance(obj, dict):
        raise ValueError('DRC top-level is not an object')
    # Normalize: --json emits flat {passed,total,counts,violations,nativeResult}
    # at top level; some raw responses nest under "result".
    data = obj
    if 'violations' not in data and isinstance(obj.get('result'), dict):
        data = obj['result']
    violations = data.get('violations')
    if not isinstance(violations, list):
        violations = []
    ce = [r for r in violations if isinstance(r, dict) and r.get('rule') == 'Connection Error']
    net_counts = collections.Counter(str(r.get('net')) for r in ce)
    sig = {n: c for n, c in net_counts.items() if n not in EXCLUDE_NETS}
    clearance = sum(1 for r in violations
                    if isinstance(r, dict) and is_clearance_rule(r.get('rule')))
    other = sum(1 for r in violations
                if isinstance(r, dict) and r.get('rule') != 'Connection Error'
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


def recover_and_check():
    """Return (ok, new_windows, detail). ok=False means stop immediately."""
    log('STUCK detected -> running python tools/eda_recover.py --recover (authorized)')
    rc, out, err = run_cmd([sys.executable, os.path.join(ROOT, 'tools', 'eda_recover.py'),
                            '--recover'], 300)
    log('recover script rc=%s output tail=%s' % (rc, (out or '')[-600:].replace('\n', ' | ')))
    ok, wins = health()
    if ok and W in wins:
        log('recovered; window UUID unchanged')
        return True, wins, ''
    log('STOpping: window after recovery = %s (old W=%s)' % (wins, W))
    return False, wins, 'window changed after recovery'


def main():
    os.makedirs(DATA, exist_ok=True)
    boards = load_boards()
    log('parsed %d boards from BOARD_PROCESS_ORDER.json (done+queue)' % len(boards))
    index = {'generated': int(time.time()), 'window': W, 'boards': []}
    write_index(index)
    consecutive_timeouts = 0

    for i, b in enumerate(boards):
        name, pcb = b['board'], b['pcb']
        entry = base_entry(b)
        log('=== [%d/%d] %s (%s) ===' % (i + 1, len(boards), name, pcb))

        # --- health gate (twice before declaring stuck, per iron law 16) ---
        status, wins = health()
        if status != 'found' or W not in wins:
            log('health gate 1: status=%s windows=%s' % (status, wins))
            time.sleep(3)
            status2, wins2 = health()
            log('health gate 2: status=%s windows=%s' % (status2, wins2))
            if status2 == 'found' and W in wins2:
                log('health recovered on second check')
            elif status2 == 'found' and wins2 and W not in wins2:
                index['boards'].append(entry)
                entry['error'] = 'STOP: window UUID changed to %s; old W no longer present' % wins2
                write_index(index)
                log('STOP: window changed to %s' % wins2)
                return 4
            else:
                ok, new_wins, detail = recover_and_check()
                if not ok:
                    entry['error'] = 'STOP after recovery: %s; new windows=%s' % (detail, new_wins)
                    index['boards'].append(entry)
                    write_index(index)
                    return 5

        dump_rel = 'tools/routing_batch/data/%s.json' % name
        dump_abs = os.path.join(DATA, name + '.json')
        drc_rel_out = os.path.join(DATA, name + '_drc_before.json')
        drc_rel_err = os.path.join(DATA, name + '_drc_before.err')

        # --- a. dump (retry once) ---
        dump_ok, dump_reason = False, ''
        for attempt in (1, 2):
            rc, out, err = run_cmd(['easyeda', 'pcb', 'dump', '--include-copper',
                                    '--out', dump_rel, '--window', W, '--doc', pcb], 180)
            log('dump attempt %d rc=%s out=%s' % (attempt, rc, (out or '').strip()[:200].replace('\n', ' | ')))
            if rc == -99:
                consecutive_timeouts += 1
            else:
                consecutive_timeouts = 0
            if rc == 0 and os.path.exists(dump_abs):
                dump_ok, dump_reason = valid_dump(dump_abs)
                if dump_ok:
                    break
            dump_reason = dump_reason or ('rc=%s err=%s' % (rc, (err or '').strip()[:300]))
            dump_reason = 'attempt%d: %s' % (attempt, dump_reason)
            if attempt == 1:
                log('dump failed (%s); retrying once' % dump_reason)
                dump_reason = ''

        if not dump_ok:
            entry['error'] = 'DUMP ERROR: ' + dump_reason
            index['boards'].append(entry)
            write_index(index)
            log('%s DUMP ERROR: %s' % (name, dump_reason))
            if consecutive_timeouts >= 3:
                ok, new_wins, detail = recover_and_check()
                if not ok:
                    return 5
                consecutive_timeouts = 0
            continue

        # --- b. raw DRC (save stdout/stderr regardless of exit code) ---
        rc, out, err = run_cmd(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120',
                                '--window', W, '--doc', pcb], 170)
        with open(drc_rel_out, 'w', encoding='utf-8', errors='replace') as f:
            f.write(out)
        with open(drc_rel_err, 'w', encoding='utf-8', errors='replace') as f:
            f.write(err)
        if rc == -99:
            consecutive_timeouts += 1
        else:
            consecutive_timeouts = 0
        log('drc rc=%s stdout_bytes=%d stderr=%s' % (rc, len(out), (err or '').strip()[:150].replace('\n', ' | ')))

        # --- c. parse DRC ---
        try:
            parsed = parse_drc(drc_rel_out)
            entry.update(parsed)
            entry['needs_route'] = entry['signal_unconnected'] > 0
            log('%s -> needs_route=%s signal_unconnected=%d signal_nets=%d clearance=%d other=%d passed=%s'
                % (name, entry['needs_route'], entry['signal_unconnected'],
                   len(entry['signal_nets']), entry['clearance'], entry['other'],
                   entry['drc_passed']))
        except Exception as e:
            entry['error'] = 'DRC PARSE ERROR: %s (drc rc=%s)' % (e, rc)
            log('%s DRC PARSE ERROR: %s' % (name, e))

        index['boards'].append(entry)
        write_index(index)

        if consecutive_timeouts >= 3:
            ok, new_wins, detail = recover_and_check()
            if not ok:
                return 5
            consecutive_timeouts = 0

    log('DONE: %d boards processed -> %s' % (len(index['boards']), INDEX_PATH))
    return 0


if __name__ == '__main__':
    sys.exit(main())
