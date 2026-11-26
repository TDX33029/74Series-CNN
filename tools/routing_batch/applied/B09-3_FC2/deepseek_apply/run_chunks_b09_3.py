#!/usr/bin/env python3
"""Serially apply B09-3_FC2 deepseek chunks with per-batch save/reload/dump/DRC.

Writes progress.jsonl. Stops hard on any nonzero exit. Never autoroutes.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

BOARD = 'B09-3_FC2'
DOC = '4236c1ccc276d795'
PROJ = '74CNN-BRD'
PROJ_UUID = '86c1d8c59be2462ebb49fab075a5c297'
WINDOW = '5adf5b61-e21f-4f17-824f-174e98216f78'
LAYER_MAP = '0=1,1=2,2=15,3=16,4=17,5=18'
BASE = os.path.dirname(os.path.abspath(__file__))
CHUNKS = os.path.join(BASE, 'chunks')
LOGS = os.path.join(BASE, 'logs')
PROGRESS = os.path.join(BASE, 'progress.jsonl')

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def run(args, out_path=None, timeout=1800):
    t0 = time.time()
    p = subprocess.run(['easyeda'] + args, cwd=r'D:\Document\tempPrj\74Series-CNN',
                       env=ENV, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=timeout)
    el = round(time.time() - t0, 1)
    if out_path:
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(p.stdout or '')
        if p.stderr:
            with open(out_path + '.stderr.log', 'w', encoding='utf-8') as f:
                f.write(p.stderr or '')
    return p.returncode, p.stdout, p.stderr, el


def load(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return None


def flat(doc):
    """Normalise easyeda responses: some nest payload under 'result'."""
    if not isinstance(doc, dict):
        return {}
    if isinstance(doc.get('result'), dict):
        merged = dict(doc)
        merged.update(doc['result'])
        return merged
    return doc


def copper_counts(dump):
    c = dump['copper']
    return len(c['lines']), len(c['vias'])


def clearances(drc):
    return [v for v in drc.get('violations', [])
            if 'clearance' in (v.get('rule') or '').lower()]


def signal_unconn(drc):
    power = {'GND', '+5V', '+VLED'}
    nets = {}
    for v in drc.get('violations', []):
        if 'connection' in (v.get('rule') or '').lower():
            n = v.get('net')
            if n not in power:
                nets[n] = nets.get(n, 0) + 1
    return sum(nets.values()), len(nets)


def main():
    idxs = sys.argv[1:] or ['%02d' % i for i in range(1, 10)]
    os.makedirs(LOGS, exist_ok=True)
    for i in idxs:
        chunk = os.path.join(CHUNKS, 'chunk_%s.json' % i)
        nets = [e['net'] for e in json.load(open(chunk, encoding='utf-8'))]
        rec = {'chunk': i, 'board': BOARD, 'window': WINDOW, 'doc': DOC, 'at': now(),
               'nets': nets}

        # apply (no dry run: dry runs already recorded for every chunk)
        apply_out = os.path.join(LOGS, 'apply_%s.json' % i)
        rc, so, se, el = run(['pcb', 'plan-apply', '--plan', chunk,
                              '--project-uuid', PROJ_UUID,
                              '--layer-map', LAYER_MAP,
                              '--doc', DOC, '--window', WINDOW], apply_out)
        a = flat(load(apply_out))
        rec['apply'] = {'exit': rc, 'ok': a.get('ok'), 'reconciled': a.get('reconciled'),
                        'passes': a.get('passes'),
                        'created': [a.get('linesCreated'), a.get('viasCreated')],
                        'deleted': [a.get('linesDeleted'), a.get('viasDeleted')],
                        'otherNetsIntact': a.get('otherNetsIntact'),
                        'mismatchCount': len(a.get('mismatches') or []),
                        'sec': el}
        if rc != 0:
            rec['result'] = 'STOP_APPLY_FAILED'
            rec['stderr'] = (se or '')[:2000]
            with open(PROGRESS, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print(json.dumps(rec, ensure_ascii=False))
            return 2

        # save
        save_out = os.path.join(LOGS, 'save_%s.json' % i)
        rc, so, se, el = run(['pcb', 'save', '--doc', DOC, '--window', WINDOW,
                              '--project', PROJ], save_out)
        s = flat(load(save_out))
        rec['save'] = {'exit': rc, 'saved': s.get('saved'), 'sec': el}
        if rc != 0:
            rec['result'] = 'STOP_SAVE_FAILED'
            with open(PROGRESS, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print(json.dumps(rec, ensure_ascii=False))
            return 3

        # reload
        reload_out = os.path.join(LOGS, 'reload_%s.json' % i)
        rc, so, se, el = run(['doc', 'reload', DOC, '--project', PROJ,
                              '--window', WINDOW], reload_out)
        rec['reload'] = {'exit': rc, 'sec': el}
        if rc != 0:
            rec['result'] = 'STOP_RELOAD_FAILED'
            with open(PROGRESS, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print(json.dumps(rec, ensure_ascii=False))
            return 4

        # fresh dump
        dump_out = os.path.join(LOGS, 'dump_%s.json' % i)
        rc, so, se, el = run(['pcb', 'dump', '--include-copper', '--out', dump_out,
                              '--doc', DOC, '--window', WINDOW, '--project', PROJ],
                            None)
        d = load(dump_out)
        if rc != 0 or not d:
            rec['result'] = 'STOP_DUMP_FAILED'
            rec['stderr'] = (se or '')[:2000]
            with open(PROGRESS, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print(json.dumps(rec, ensure_ascii=False))
            return 5
        rec['dump'] = {'exit': rc, 'lines': len(d['copper']['lines']),
                       'vias': len(d['copper']['vias']),
                       'components': len(d['components']),
                       'copperLayers': d.get('copperLayers'),
                       'identityVerified': d['capture'].get('identityVerified'),
                       'docMatch': d['capture'].get('documentUuid') == DOC,
                       'sec': el}

        # DRC
        drc_out = os.path.join(LOGS, 'drc_%s.json' % i)
        rc, so, se, el = run(['pcb', 'drc', '--json', '--timeout', '120',
                              '--doc', DOC, '--window', WINDOW, '--project', PROJ],
                            drc_out)
        drc = flat(load(drc_out))
        cl = clearances(drc)
        su, sn = signal_unconn(drc)
        rec['drc'] = {'exit': rc, 'total': drc.get('total'),
                      'counts': drc.get('counts'),
                      'clearance': len(cl),
                      'signalUnconn': su, 'signalNets': sn,
                      'clearanceSamples': cl[:3], 'sec': el}
        rec['at_end'] = now()
        rec['result'] = 'OK' if (a.get('ok') and a.get('reconciled')
                                 and a.get('otherNetsIntact') and not cl) else 'CHECK'
        with open(PROGRESS, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(json.dumps({k: rec[k] for k in ('chunk', 'result', 'apply', 'drc')},
                         ensure_ascii=False))
        if rec['result'] != 'OK':
            print('STOP: batch %s not OK' % i)
            return 6
    return 0


if __name__ == '__main__':
    sys.exit(main())
