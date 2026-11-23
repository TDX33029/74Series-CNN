"""Sequential B05-2_POOL1 autoroute driver: 6 nets/batch, 6 layers, DRC clearance gate."""
import json, os, subprocess, sys, time

WIN = os.environ.get('B05_WINDOW', 'f28ea04a-8bbf-4bf5-96ea-aa81ebbc3a65')
BASE = 'tools/route_b01/route_b05'
IGNORE = ['GND', '+5V', '+VLED']
LAYERS = '1,2,15,16,17,18'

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


def main():
    batches = json.load(open(BASE + '/_batches.json', encoding='utf-8'))
    prog_path = BASE + '/_progress.jsonl'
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
    pf = open(prog_path, 'a', encoding='utf-8')
    for idx in range(start, end):
        if idx in done:
            print('skip done batch', idx, flush=True)
            continue
        nets = batches[idx]
        t0 = time.time()
        args = ['easyeda', 'pcb', 'autoroute', '--layers', LAYERS]
        for n in IGNORE:
            args += ['--ignore-net', n]
        for n in nets:
            args += ['--net', n]
        args += ['--window', WIN]
        out, rc, dt = run(args, 600)
        write(BASE + '/_b%d_autoroute.txt' % idx, out)
        if rc != 0 or 'NO_CONNECTOR' in out or 'no EasyEDA connector' in out or 'DISPATCH_FAILED' in out:
            print('CONNECTOR/ROUTER FAILURE in batch %d (rc=%s) - STOPPING' % (idx, rc), flush=True)
            print(out[-600:], flush=True)
            pf.close()
            return
        obj = parse_blob(out)
        router = (obj or {}).get('router', {}) if isinstance(obj, dict) else {}
        created = (obj or {}).get('created', {}) if isinstance(obj, dict) else {}
        router_ok = bool(router.get('success')) and rc == 0
        # mandatory gate sequence
        sout, src, sdt = run(['easyeda', 'pcb', 'save', '--window', WIN], 180)
        rout, rrc, rdt = run(['easyeda', 'doc', 'reload', '--window', WIN], 180)
        dout, drc, ddt = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120', '--window', WIN], 300)
        write(BASE + '/_b%d_drc.json' % idx, dout)
        dobj = parse_blob(dout)
        if not isinstance(dobj, dict) or 'counts' not in dobj or (isinstance(dobj.get('error'), dict)):
            print('DRC FAILURE in batch %d - STOPPING' % idx, flush=True)
            print(dout[-600:], flush=True)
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
            break
        if not router_ok:
            print('router not ok in batch %d (rc=%s) - continuing but flagged' % (idx, rc), flush=True)
    pf.close()


if __name__ == '__main__':
    main()
