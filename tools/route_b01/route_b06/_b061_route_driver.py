"""B06-1_CONV2 sequential autoroute driver: 6 nets/batch, 6 layers, DRC clearance gate.

Pinned to fixed window + target PCB doc via --window/--doc.
MSYS_NO_PATHCONV=1 in env so slash-containing net names pass verbatim.
After every batch: pcb save -> doc reload -> pcb drc --json, gate clearance==0.
Resumable: _b061_progress.jsonl records batches whose router ok AND clearance==0.
Wall-clock budget (default 6900 s = 115 min); stops cleanly and defers remaining
batches to the user when reached, leaving time for final verification.
Hard nets that fail are recorded and skipped (never forced) so routing continues.
"""
import json, os, subprocess, sys, time

WIN = 'ef42dd01-a669-4fed-9927-cdeaa6c70a36'  # re-acquired after EDA recovery (original f8898ff2-... died)
DOC = '1065a48992fe514e'
PROJ = '74CNN-BRD'
BASE = 'tools/route_b01/route_b06'
IGNORE = ['GND', '+5V', '+VLED']
LAYERS = '1,2,15,16,17,18'
BUDGET_SEC = int(os.environ.get('ROUTE_BUDGET_SEC', '6900'))
ROUTER_TIMEOUT = os.environ.get('ROUTER_TIMEOUT', '10m')
RUN_TIMEOUT = int(os.environ.get('RUN_TIMEOUT', '600'))

env = dict(os.environ)
env['MSYS_NO_PATHCONV'] = '1'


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


def base_cmd():
    return ['--window', WIN, '--doc', DOC, '--project', PROJ]


def main():
    batches = json.load(open(BASE + '/_b061_batches.json', encoding='utf-8'))
    prog_path = BASE + '/_b061_progress.jsonl'
    done = set()
    if os.path.exists(prog_path):
        for line in open(prog_path, encoding='utf-8'):
            try:
                rec = json.loads(line)
                if rec.get('clearance') == 0 and rec.get('router', {}).get('ok'):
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
        elapsed_total = time.time() - t_start
        if elapsed_total > BUDGET_SEC:
            note = {'batch': idx, 'note': 'TIME BUDGET reached; deferred to user',
                    'elapsed_total': round(elapsed_total, 1)}
            pf.write(json.dumps(note, ensure_ascii=False) + '\n'); pf.flush()
            print('TIME BUDGET reached at batch %d - deferring remaining to user' % idx, flush=True)
            break
        nets = batches[idx]
        t0 = time.time()
        args = ['easyeda', 'pcb', 'autoroute', '--layers', LAYERS,
                '--corner', '45', '--timeout', ROUTER_TIMEOUT]
        for n in IGNORE:
            args += ['--ignore-net', n]
        for n in nets:
            args += ['--net', n]
        args += base_cmd()
        out, rc, dt = run(args, RUN_TIMEOUT)
        write(BASE + '/_b061_b%d_autoroute.txt' % idx, out)
        # Connector-level failures stop the whole run.
        if 'NO_CONNECTOR' in out or 'no EasyEDA connector' in out or 'DISPATCH_FAILED' in out:
            print('CONNECTOR FAILURE in batch %d (rc=%s) - STOPPING' % (idx, rc), flush=True)
            print(out[-800:].encode('ascii', 'backslashreplace').decode('ascii'), flush=True)
            pf.write(json.dumps({'batch': idx, 'note': 'connector failure, stopped',
                                 'rc': str(rc)}, ensure_ascii=False) + '\n'); pf.flush()
            pf.close()
            return
        obj = parse_blob(out)
        router = (obj or {}).get('router', {}) if isinstance(obj, dict) else {}
        created = (obj or {}).get('created', {}) if isinstance(obj, dict) else {}
        no_change = 'changed nothing' in out.lower()
        router_ok = bool(router.get('success')) and rc == 0 and not no_change
        # mandatory gate sequence
        sout, src, sdt = run(['easyeda', 'pcb', 'save'] + base_cmd(), 180)
        rout, rrc, rdt = run(['easyeda', 'doc', 'reload', DOC, '--project', PROJ, '--window', WIN], 180)
        if rrc != 0:
            print('RELOAD FAILURE in batch %d - STOPPING' % idx, flush=True)
            pf.write(json.dumps({'batch': idx, 'note': 'reload failure, stopped'},
                                ensure_ascii=False) + '\n'); pf.flush()
            pf.close()
            return
        dout, drc, ddt = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120'] + base_cmd(), 300)
        write(BASE + '/_b061_b%d_drc.json' % idx, dout)
        dobj = parse_blob(dout)
        if not isinstance(dobj, dict) or 'counts' not in dobj or isinstance(dobj.get('error'), dict):
            print('DRC FAILURE in batch %d - STOPPING' % idx, flush=True)
            print(dout[-800:], flush=True)
            pf.write(json.dumps({'batch': idx, 'note': 'DRC failure, stopped'},
                                ensure_ascii=False) + '\n'); pf.flush()
            pf.close()
            return
        counts = dobj.get('counts', {})
        if not isinstance(counts, dict):
            counts = {}
        clearance = sum(int(c) for name, c in counts.items() if 'clearance' in str(name).lower())
        rec = {
            'batch': idx, 'nets': nets, 'router': {
                'ok': router_ok, 'success': router.get('success'),
                'successNetsCount': router.get('successNetsCount'),
                'totalNetsCount': router.get('totalNetsCount'),
                'failedNets': router.get('failedNets'),
                'durationMs': router.get('duration')},
            'created': created, 'no_change': no_change, 'rc': str(rc),
            'save_rc': src, 'reload_rc': rrc, 'drc_rc': drc,
            'counts': counts, 'clearance': clearance,
            'elapsed': round(time.time() - t0, 1),
        }
        pf.write(json.dumps(rec, ensure_ascii=False) + '\n')
        pf.flush()
        print('batch %02d rc=%s nets=%s/%s created=%s clearance=%s conn=%s no_change=%s elapsed=%.1fs total=%.0fs' % (
            idx, rc, router.get('successNetsCount'), router.get('totalNetsCount'),
            created, clearance, counts.get('Connection Error', 0), no_change,
            rec['elapsed'], time.time() - t_start), flush=True)
        if clearance > 0:
            print('CLEARANCE VIOLATIONS in batch %d - STOPPING for manual fix' % idx, flush=True)
            print('counts:', json.dumps(counts, ensure_ascii=False), flush=True)
            pf.close()
            return
        if not router_ok:
            print('batch %d router not ok (rc=%s no_change=%s) - recording & skipping hard nets' % (
                idx, rc, no_change), flush=True)
    pf.close()
    print('ALL BATCHES DONE', flush=True)


if __name__ == '__main__':
    main()
