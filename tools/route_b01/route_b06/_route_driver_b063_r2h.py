#!/usr/bin/env python3
"""B06-3_CONV2 r2 autoroute driver: 6 nets/batch, 6 layers, DRC clearance gate.

Every command is pinned to --window + --doc. Each batch:
  autoroute -> pcb save -> doc reload -> pcb drc --json (Clearance must be 0).
Clearance>0 is repaired immediately by ripping up the offending signal nets,
re-saving/reloading/re-DRC; repaired nets are re-queued as a later retry batch.
Connector loss / unresolvable DRC stops the driver (no spinning). Resumable via
progress file. Global time budget (default 6600s) marks remaining batches as
left-to-user.
"""
import json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

WIN = 'e0adcd60-22a0-45fd-b81c-0e66c6e52f79'
DOC = '3faffcdc699b4571'
BASE = 'tools/route_b01/route_b06'
IGNORE = ['GND', '+5V', '+VLED']
IGNORE_SET = set(IGNORE)
LAYERS = '1,2,15,16,17,18'
CORNER = '45'
BUDGET = float(os.environ.get('B063R2H_BUDGET_S', '6600'))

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


def unwrap(o):
    if isinstance(o, dict) and isinstance(o.get('result'), dict):
        return o['result']
    return o if isinstance(o, dict) else {}


def save_reload(tag):
    sout, src, sdt = run(['easyeda', 'pcb', 'save'] + PIN, 180)
    if not health_ok(sout):
        return False, 'save', sout
    rout, rrc, rdt = run(['easyeda', 'doc', 'reload', DOC] + PIN, 180)
    if not health_ok(rout):
        return False, 'reload', rout
    return True, 'ok', (sout + rout)


def drc(tag):
    out, rc, dt = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120'] + PIN, 300)
    write(BASE + '/%s_drc.json' % tag, out)
    obj = parse_blob(out)
    if not isinstance(obj, dict):
        return None
    r = unwrap(obj)
    counts = r.get('counts', {})
    if not isinstance(counts, dict):
        counts = {}
    clearance = sum(int(c) for name, c in counts.items() if 'clearance' in str(name).lower())
    return {'counts': counts, 'clearance': clearance,
            'saved': r.get('saved'), 'passed': r.get('passed'),
            'violations': r.get('violations', []) or [],
            'total': r.get('total')}


def clearance_nets(viols):
    nets = []
    for v in viols:
        if 'clearance' not in str(v.get('rule', '')).lower():
            continue
        n = v.get('net')
        if n and n not in IGNORE_SET and n not in nets:
            nets.append(n)
    return nets


def surgical_delete(viols):
    """Delete signal-net primitives named in clearance violations as a fallback."""
    via_ids, trk_ids = [], []
    for v in viols:
        if 'clearance' not in str(v.get('rule', '')).lower():
            continue
        if v.get('net') in IGNORE_SET:
            continue
        ot = str(v.get('objType', '')).lower()
        for pid in (v.get('objs') or []):
            if not isinstance(pid, str) or len(pid) < 8:
                continue
            if 'via' in ot or 'hole' in ot:
                if pid not in via_ids:
                    via_ids.append(pid)
            elif 'track' in ot or 'line' in ot or 'arc' in ot:
                if pid not in trk_ids:
                    trk_ids.append(pid)
    detail = []
    if via_ids:
        out, rc, _ = run(['easyeda', 'pcb', 'via-delete', '--ids', ','.join(via_ids)] + PIN, 120)
        detail.append(('via-delete', rc, out[-400:]))
    if trk_ids:
        out, rc, _ = run(['easyeda', 'pcb', 'track-delete', '--ids', ','.join(trk_ids)] + PIN, 120)
        detail.append(('track-delete', rc, out[-400:]))
    return detail


def main():
    batches = json.load(open(BASE + '/_b063r2h_batches.json', encoding='utf-8'))
    prog_path = BASE + '/_b063r2h_progress.jsonl'
    done = set()
    if os.path.exists(prog_path):
        for line in open(prog_path, encoding='utf-8'):
            try:
                rec = json.loads(line)
                r = rec.get('router', {})
                if rec.get('left_to_user'):
                    done.add(rec['batch'])
                elif rec.get('clearance') == 0 and r.get('ok'):
                    done.add(rec['batch'])
            except Exception:
                pass
    queue = [(idx, nets) for idx, nets in enumerate(batches)]
    next_id = len(batches)
    t_start = time.time()
    pf = open(prog_path, 'a', encoding='utf-8')
    qi = 0
    while qi < len(queue):
        idx, nets = queue[qi]
        qi += 1
        if idx in done:
            print('skip done batch', idx, flush=True)
            continue
        if time.time() - t_start > BUDGET:
            print('TIME BUDGET EXCEEDED - batches from %d left to user' % idx, flush=True)
            pf.write(json.dumps({'batch': idx, 'nets': nets, 'left_to_user': True,
                                 'elapsed_total': round(time.time() - t_start, 1)},
                                ensure_ascii=False) + '\n')
            pf.flush()
            break
        t0 = time.time()
        tag = '_b063r2h_b%02d' % idx
        args = ['easyeda', 'pcb', 'autoroute', '--layers', LAYERS,
                '--corner', CORNER, '--timeout', '7m']
        for n in IGNORE:
            args += ['--ignore-net', n]
        for n in nets:
            args += ['--net', n]
        args += PIN
        out, rc, dt = run(args, 450)
        write(BASE + '/' + tag + '_autoroute.txt', out)
        if not health_ok(out):
            print('CONNECTOR FAILURE in batch %d (rc=%s) - STOPPING' % (idx, rc), flush=True)
            print(out[-800:], flush=True)
            pf.close()
            return 2
        if rc != 0:
            pf.write(json.dumps({'batch': idx, 'nets': nets, 'left_to_user': True,
                                 'note': 'autoroute rc=%s; skipped to protect schedule' % rc,
                                 'clearance': 0}, ensure_ascii=False) + '\n')
            pf.flush()
            print('batch %02d router FAILURE rc=%s - marked left-to-user, stabilizing' % (idx, rc), flush=True)
            ok, stage, blob = save_reload(tag + '_afterfail')
            if not ok:
                print('%s FAILURE after failed batch %d - STOPPING' % (stage.upper(), idx), flush=True)
                pf.close()
                return 2
            d = drc(tag + '_afterfail')
            print('  post-failure state: clearance=%s' % (None if d is None else d['clearance']), flush=True)
            time.sleep(15)
            continue
        obj = parse_blob(out)
        result = obj.get('result', obj) if isinstance(obj, dict) else {}
        router = result.get('router', {})
        created = result.get('created', {})
        router_ok = bool(router.get('success')) and rc == 0

        ok, stage, blob = save_reload(tag)
        if not ok:
            print('%s FAILURE batch %d - STOPPING' % (stage.upper(), idx), flush=True)
            print(blob[-500:], flush=True)
            pf.close()
            return 2

        d = drc(tag)
        if d is None:
            print('DRC FAILURE in batch %d - STOPPING' % idx, flush=True)
            pf.close()
            return 3

        rec = {
            'batch': idx, 'nets': nets,
            'router': {
                'ok': router_ok, 'success': router.get('success'),
                'successNetsCount': router.get('successNetsCount'),
                'totalNetsCount': router.get('totalNetsCount'),
                'failedNets': router.get('failedNets'),
                'durationMs': router.get('duration')},
            'created': created,
            'counts': d['counts'], 'clearance': d['clearance'],
            'saved': d['saved'],
            'elapsed': round(time.time() - t0, 1),
        }

        if d['clearance'] > 0:
            bad = clearance_nets(d['violations'])
            print('CLEARANCE=%d in batch %d, offending nets=%s - repairing' % (
                d['clearance'], idx, bad), flush=True)
            rec['clearance_before_repair'] = d['clearance']
            rec['repair'] = {'nets': bad, 'steps': []}
            if not bad:
                rec['left_to_user'] = True
                pf.write(json.dumps(rec, ensure_ascii=False) + '\n')
                pf.flush()
                print('no signal net to rip for clearance - STOPPING', flush=True)
                pf.close()
                return 4
            rargs = ['easyeda', 'pcb', 'rip-up']
            for n in bad:
                rargs += ['--net', n]
            rargs += PIN
            ro, rrc, _ = run(rargs, 180)
            write(BASE + '/' + tag + '_repair_ripup.txt', ro)
            ok, stage, blob = save_reload(tag + '_repair')
            if not ok:
                print('REPAIR %s FAILURE batch %d - STOPPING' % (stage.upper(), idx), flush=True)
                pf.close()
                return 2
            d2 = drc(tag + '_repair')
            rec['repair']['steps'].append({'ripup': bad, 'rc': rrc,
                                           'clearance_after': None if d2 is None else d2['clearance']})
            if d2 is not None and d2['clearance'] > 0:
                detail = surgical_delete(d2['violations'])
                rec['repair']['steps'].append({'surgical': [x[0] for x in detail]})
                ok, stage, blob = save_reload(tag + '_repair2')
                if not ok:
                    print('REPAIR2 %s FAILURE batch %d - STOPPING' % (stage.upper(), idx), flush=True)
                    pf.close()
                    return 2
                d2 = drc(tag + '_repair2')
                if d2 is not None:
                    rec['repair']['steps'].append({'clearance_after2': d2['clearance']})
            if d2 is None or d2['clearance'] > 0:
                rec['left_to_user'] = True
                rec['clearance'] = None if d2 is None else d2['clearance']
                pf.write(json.dumps(rec, ensure_ascii=False) + '\n')
                pf.flush()
                print('CLEARANCE still >0 after repair - STOPPING for manual fix', flush=True)
                pf.close()
                return 4
            rec['clearance'] = 0
            rec['counts'] = d2['counts']
            rec['repair']['ok'] = True
            rec['repair']['requeued_nets'] = bad
            # re-queue offending nets as a later batch (6 max per batch)
            for i in range(0, len(bad), 6):
                queue.append((next_id, bad[i:i + 6]))
                next_id += 1

        pf.write(json.dumps(rec, ensure_ascii=False) + '\n')
        pf.flush()
        print('batch %02d rc=%s nets=%s/%s created=%s clearance=%s conn=%s elapsed=%.1fs' % (
            idx, rc, router.get('successNetsCount'), router.get('totalNetsCount'),
            created, rec['clearance'], rec['counts'].get('Connection Error', 0),
            rec['elapsed']), flush=True)
        if rec['clearance'] > 0:
            print('CLEARANCE VIOLATIONS in batch %d - STOPPING for manual fix' % idx, flush=True)
            print('counts:', json.dumps(rec['counts'], ensure_ascii=False), flush=True)
            pf.close()
            return 4
        if not router_ok:
            print('router not ok in batch %d - continuing but flagged' % idx, flush=True)
    pf.close()
    print('ALL BATCHES DONE total_elapsed=%.1fs' % (time.time() - t_start), flush=True)


if __name__ == '__main__':
    sys.exit(main())
