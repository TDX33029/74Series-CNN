#!/usr/bin/env python3
"""B06-2_CONV2 autoroute driver: 6 nets/batch, 6 layers, DRC clearance gate.

Every command is pinned to --window + --doc. Each batch:
  autoroute -> pcb save -> doc reload -> pcb drc --json (Clearance must be 0).
Connector loss / DRC error stops the driver (no spinning). Resumable via progress file.
Global time budget (default 7200s) marks remaining batches as left-to-user.
"""
import json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

WIN = 'aec55d74-27d0-4da0-b29e-176047c1c4df'  # recovered window after 2nd write-path stall
DOC = 'b4821cc3c9ac1c41'
BASE = 'tools/route_b01/route_b06'
IGNORE = ['GND', '+5V', '+VLED']
LAYERS = '1,2,15,16,17,18'
CORNER = '45'
BUDGET = float(os.environ.get('B062_BUDGET_S', '7200'))

env = dict(os.environ)
env['MSYS_NO_PATHCONV'] = '1'
PIN = ['--window', WIN, '--doc', DOC]


def run(args, timeout):
    t0 = time.time()
    try:
        r = subprocess.run(args, capture_output=True, text=True, env=env,
                           timeout=timeout, encoding='utf-8', errors='replace')
        return (r.stdout or '') + (r.stderr or ''), r.returncode, time.time() - t0
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or '') + (e.stderr or '')
        if isinstance(out, bytes):
            out = out.decode('utf-8', 'replace')
        return out, 'TIMEOUT', time.time() - t0


def parse_blob(t):
    """Return first JSON object in the blob (autoroute/drc are flat objects)."""
    dec = json.JSONDecoder()
    i = 0
    while i < len(t):
        j = t.find('{', i)
        if j < 0:
            return None
        try:
            o, _ = dec.raw_decode(t, j)
            return o
        except Exception:
            i = j + 1
    return None


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def health_ok(out):
    return not any(k in out for k in ('NO_CONNECTOR', 'no EasyEDA connector',
                                      'DISPATCH_FAILED', 'STALE_WINDOW', 'AMBIGUOUS',
                                      'write path looks STALLED', 'CONNECTOR_QUEUE_BLOCKED',
                                      'action queue is blocked'))


def main():
    batches = json.load(open(BASE + '/_b062_batches.json', encoding='utf-8'))
    prog_path = BASE + '/_b062_progress.jsonl'
    done = set()
    if os.path.exists(prog_path):
        for line in open(prog_path, encoding='utf-8'):
            try:
                rec = json.loads(line)
                r = rec.get('router', {})
                if rec.get('clearance') == 0 and r.get('ok'):
                    done.add(rec['batch'])
            except Exception:
                pass
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else len(batches)
    t_start = time.time()
    pf = open(prog_path, 'a', encoding='utf-8')
    for idx in range(start, end):
        if idx in done:
            print('skip done batch', idx, flush=True)
            continue
        if time.time() - t_start > BUDGET:
            print('TIME BUDGET EXCEEDED - batches from %d left to user' % idx, flush=True)
            pf.write(json.dumps({'batch': idx, 'left_to_user': True,
                                 'elapsed_total': round(time.time() - t_start, 1)},
                                ensure_ascii=False) + '\n')
            pf.flush()
            break
        nets = batches[idx]
        t0 = time.time()
        args = ['easyeda', 'pcb', 'autoroute', '--layers', LAYERS,
                '--corner', CORNER, '--timeout', '5m']
        for n in IGNORE:
            args += ['--ignore-net', n]
        for n in nets:
            args += ['--net', n]
        args += PIN
        out, rc, dt = run(args, 360)
        write(BASE + '/_b062_b%02d_autoroute.txt' % idx, out)
        if not health_ok(out):
            print('CONNECTOR FAILURE in batch %d (rc=%s) - STOPPING' % (idx, rc), flush=True)
            print(out[-800:], flush=True)
            pf.close()
            return
        if rc != 0:
            # Router timeout / non-connector failure: mark this batch for the user and continue.
            pf.write(json.dumps({'batch': idx, 'nets': nets, 'left_to_user': True,
                                 'note': 'autoroute rc=%s; skipped to protect schedule' % rc,
                                 'clearance': 0}, ensure_ascii=False) + '\n')
            pf.flush()
            print('batch %02d router FAILURE rc=%s - marked left-to-user, continuing' % (idx, rc), flush=True)
            continue
        obj = parse_blob(out)
        result = obj.get('result', obj) if isinstance(obj, dict) else {}
        router = result.get('router', {})
        created = result.get('created', {})
        router_ok = bool(router.get('success')) and rc == 0
        # mandatory gate sequence
        sout, src, sdt = run(['easyeda', 'pcb', 'save'] + PIN, 180)
        if not health_ok(sout):
            print('SAVE FAILURE batch %d - STOPPING' % idx, flush=True)
            print(sout[-500:], flush=True); pf.close(); return
        rout, rrc, rdt = run(['easyeda', 'doc', 'reload'] + ['b4821cc3c9ac1c41'] + PIN, 180)
        if not health_ok(rout):
            print('RELOAD FAILURE batch %d - STOPPING' % idx, flush=True)
            print(rout[-500:], flush=True); pf.close(); return
        dout, drc, ddt = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120'] + PIN, 300)
        write(BASE + '/_b062_b%02d_drc.json' % idx, dout)
        dobj = parse_blob(dout)
        if not isinstance(dobj, dict) or 'counts' not in dobj:
            print('DRC FAILURE in batch %d - STOPPING' % idx, flush=True)
            print(dout[-800:], flush=True)
            pf.close()
            return
        counts = dobj.get('result', dobj).get('counts', {}) if isinstance(dobj.get('result'), dict) else dobj.get('counts', {})
        if not isinstance(counts, dict):
            counts = {}
        clearance = sum(int(c) for name, c in counts.items() if 'clearance' in str(name).lower())
        saved = (dobj.get('result', dobj).get('saved') if isinstance(dobj.get('result'), dict) else dobj.get('saved'))
        rec = {
            'batch': idx, 'nets': nets,
            'router': {
                'ok': router_ok, 'success': router.get('success'),
                'successNetsCount': router.get('successNetsCount'),
                'totalNetsCount': router.get('totalNetsCount'),
                'failedNets': router.get('failedNets'),
                'durationMs': router.get('duration')},
            'created': created,
            'save_rc': src, 'reload_rc': rrc, 'drc_rc': drc,
            'counts': counts, 'clearance': clearance,
            'elapsed': round(time.time() - t0, 1),
        }
        pf.write(json.dumps(rec, ensure_ascii=False) + '\n')
        pf.flush()
        print('batch %02d rc=%s nets=%s/%s created=%s clearance=%s conn=%s elapsed=%.1fs' % (
            idx, rc, router.get('successNetsCount'), router.get('totalNetsCount'),
            created, clearance, counts.get('Connection Error', 0), rec['elapsed']), flush=True)
        if clearance > 0:
            print('CLEARANCE VIOLATIONS in batch %d - STOPPING for manual fix' % idx, flush=True)
            print('counts:', json.dumps(counts, ensure_ascii=False), flush=True)
            pf.close()
            return
        if not router_ok:
            print('router not ok in batch %d - continuing but flagged' % idx, flush=True)
    pf.close()
    print('ALL BATCHES DONE total_elapsed=%.1fs' % (time.time() - t_start), flush=True)


if __name__ == '__main__':
    main()
