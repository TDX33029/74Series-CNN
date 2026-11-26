#!/usr/bin/env python3
"""Sequential plan-apply driver for B08-3_FC1 frozen deepseek plan (8 chunks).

Usage: python -I run_apply_b08_3.py <tag> [<tag> ...]

Per batch: selfcheck -> dry-run -> apply -> save -> doc reload -> fresh dump -> DRC.
Stops at first non-ok result; never saves a partial/failed apply.

Iron rules: only `pcb plan-apply`; explicit --window/--project/--doc;
--layer-map 0=1,1=2,2=15,3=16,4=17,5=18; --project-uuid fixed; apply timeout 1800 s.
"""
import datetime
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '5adf5b61-e21f-4f17-824f-174e98216f78'
PU = '86c1d8c59be2462ebb49fab075a5c297'
DOC = '02934d45a8fe13ce'
BOARD = 'B08-3_FC1'
LM = '0=1,1=2,2=15,3=16,4=17,5=18'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD, 'deepseek_apply')
PLANDIR = os.path.join(BASE, 'plan_chunks')
LOGDIR = os.path.join(BASE, 'logs')
PROG = os.path.join(LOGDIR, 'progress.jsonl')
COMMON = ['--project', '74CNN-BRD', '--doc', DOC, '--window', W]
PLAN_ARGS = ['--project-uuid', PU, '--layer-map', LM] + COMMON
APPLY_TIMEOUT = 1800
OTHER_TIMEOUT = 900


def run(args, timeout):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout)
    return p.returncode, p.stdout or '', p.stderr or ''


def write_log(name, out, err):
    with open(os.path.join(LOGDIR, name), 'w', encoding='utf-8') as f:
        f.write(out)
    with open(os.path.join(LOGDIR, name + '.stderr'), 'w', encoding='utf-8') as f:
        f.write(err)


def record(rec):
    with open(os.path.join(LOGDIR, 'chunk_%s_status.json' % rec['chunk']), 'w',
              encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)


def append_progress(rec):
    os.makedirs(LOGDIR, exist_ok=True)
    with open(PROG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def health_window():
    c, o, e = run(['easyeda', 'health'], 120)
    try:
        d = json.loads(o[o.index('{'):o.rindex('}') + 1])
        ws = d['found']['raw']['windows']
        return any(w['windowId'] == W for w in ws), ws
    except Exception as ex:
        return False, 'parse-error:%s' % ex


def fail(rec, reason, code):
    rec['failed'] = reason
    rec['at_end'] = datetime.datetime.now().isoformat()
    rec['health_at_failure'] = health_window()
    record(rec)
    append_progress(rec)
    print('STOP chunk %s: %s' % (rec['chunk'], reason), flush=True)
    sys.exit(code)


def drc_summary(path):
    try:
        d = json.load(open(path, encoding='utf-8'))
    except Exception as ex:
        return {'parse_error': str(ex)}
    v = d.get('violations') or []
    counts = {}
    for r in v:
        counts[r.get('rule')] = counts.get(r.get('rule'), 0) + 1
    power = ('GND', '+5V', '+VLED')
    sig = [r for r in v if r.get('rule') == 'Connection Error'
           and not any(p in (r.get('net') or '') for p in power)]
    return {'passed': d.get('passed'), 'total': d.get('total'), 'counts': counts,
            'signal_unconnected': len(sig),
            'signal_nets': len(set(r.get('net') for r in sig)),
            'clearance': sum(1 for r in v if r.get('rule') != 'Connection Error')}


def main():
    tags = sys.argv[1:]
    if not tags:
        raise SystemExit('usage: run_apply_b08_3.py <tag> [<tag> ...]')
    os.makedirs(LOGDIR, exist_ok=True)
    print('DRIVER board=%s tags=%s W=%s' % (BOARD, ','.join(tags), W), flush=True)
    for tag in tags:
        plan = os.path.join(PLANDIR, 'chunk_%s.json' % tag)
        rec = {'chunk': tag, 'board': BOARD, 'window': W, 'doc': DOC,
               'at': datetime.datetime.now().isoformat(),
               'run': 'run_apply_b08_3.py'}
        record(rec)

        c, o, e = run(['python', '-I', 'tools/routing_batch/_selfcheck/check_plan2.py', plan], 300)
        write_log('chunk_%s_selfcheck.log' % tag, o + e, '')
        ok = c == 0 and 'RESULT: PASS' in o
        rec['selfcheck'] = {'exit': c, 'pass': ok}
        record(rec)
        if not ok:
            fail(rec, 'selfcheck failed', 2)
        print('chunk %s selfcheck PASS' % tag, flush=True)

        c, o, e = run(['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS + ['--dry-run'],
                      APPLY_TIMEOUT)
        write_log('chunk_%s_dryrun.json' % tag, o, e)
        try:
            dr = json.loads(o)
        except Exception:
            dr = {}
        rec['dryrun'] = {'exit': c, 'ok': dr.get('ok'), 'dryRun': dr.get('dryRun'),
                         'otherNetsIntact': dr.get('otherNetsIntact'),
                         'created': [dr.get('linesCreated'), dr.get('viasCreated')],
                         'deleted': [dr.get('linesDeleted'), dr.get('viasDeleted')],
                         'nets': dr.get('replaceNets')}
        record(rec)
        if c != 0 or dr.get('ok') is not True or dr.get('dryRun') is not True \
                or dr.get('otherNetsIntact') is not True:
            fail(rec, 'dry-run failed', 3)
        print('chunk %s dryrun ok created=%s' % (tag, rec['dryrun']['created']), flush=True)

        c, o, e = run(['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS,
                      APPLY_TIMEOUT)
        write_log('chunk_%s_apply.json' % tag, o, e)
        try:
            ap = json.loads(o)
        except Exception:
            ap = {}
        rec['apply'] = {'exit': c, 'ok': ap.get('ok'), 'reconciled': ap.get('reconciled'),
                        'passes': ap.get('passes'),
                        'created': [ap.get('linesCreated'), ap.get('viasCreated')],
                        'deleted': [ap.get('linesDeleted'), ap.get('viasDeleted')],
                        'otherNetsIntact': ap.get('otherNetsIntact'),
                        'nets': ap.get('replaceNets'),
                        'mismatches': ap.get('mismatches')}
        record(rec)
        if c != 0 or ap.get('ok') is not True or ap.get('reconciled') is not True \
                or ap.get('otherNetsIntact') is not True:
            fail(rec, 'apply failed: exit=%s ok=%s reconciled=%s mismatches=%s' %
                 (c, ap.get('ok'), ap.get('reconciled'), str(ap.get('mismatches'))[:400]), 4)
        print('chunk %s APPLY ok reconciled created=%s nets=%d' %
              (tag, rec['apply']['created'], len(ap.get('replaceNets') or [])), flush=True)

        c, o, e = run(['easyeda', 'pcb', 'save'] + COMMON, OTHER_TIMEOUT)
        write_log('chunk_%s_save.json' % tag, o, e)
        try:
            so = json.loads(o)
            saved = so.get('ok') is True and so.get('result', {}).get('saved') is True
        except Exception:
            saved = False
        rec['save'] = {'exit': c, 'saved': saved}
        record(rec)
        if c != 0 or not saved:
            fail(rec, 'save failed', 5)
        print('chunk %s SAVED' % tag, flush=True)

        c, o, e = run(['easyeda', 'doc', 'reload', DOC, '--project', '74CNN-BRD',
                       '--window', W], OTHER_TIMEOUT)
        write_log('chunk_%s_reload.txt' % tag, o, e)
        rec['reload'] = {'exit': c, 'ok': c == 0, 'out': (o + e).strip()[:400]}
        record(rec)
        if c != 0:
            fail(rec, 'doc reload failed: %s' % (o + e).strip()[:300], 6)
        print('chunk %s RELOAD ok' % tag, flush=True)

        c, o, e = run(['easyeda', 'doc', 'ready', '--project', '74CNN-BRD', '--window', W],
                      OTHER_TIMEOUT)
        write_log('chunk_%s_ready.txt' % tag, o, e)
        rec['ready'] = {'exit': c, 'ok': c == 0}
        record(rec)
        if c != 0:
            fail(rec, 'doc ready failed: %s' % (o + e).strip()[:300], 6)

        dump = os.path.join(BASE, '_after_%s.json' % tag)
        c, o, e = run(['easyeda', 'pcb', 'dump', '--include-copper', '--out', dump] + COMMON,
                      OTHER_TIMEOUT)
        write_log('chunk_%s_dump.txt' % tag, o, e)
        rec['dump'] = {'exit': c, 'out': (o + e).strip()[:300]}
        record(rec)
        if c != 0 or not os.path.exists(dump):
            fail(rec, 'per-batch dump failed', 7)

        drcp = os.path.join(BASE, '_batch_%s_drc.json' % tag)
        c, o, e = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120'] + COMMON,
                      OTHER_TIMEOUT)
        with open(drcp, 'w', encoding='utf-8') as f:
            f.write(o)
        write_log('chunk_%s_drc.txt' % tag, '', e)
        rec['drc'] = drc_summary(drcp)
        rec['drc']['exit'] = c
        record(rec)
        if 'parse_error' in rec['drc']:
            fail(rec, 'per-batch DRC unparsable', 8)
        print('chunk %s DRC total=%s signal=%s nets=%s clearance=%s' %
              (tag, rec['drc']['total'], rec['drc']['signal_unconnected'],
               rec['drc']['signal_nets'], rec['drc']['clearance']), flush=True)
        if rec['drc']['clearance']:
            append_progress(rec)
            print('STOP chunk %s: CLEARANCE>0' % tag, flush=True)
            sys.exit(9)

        h, hw = health_window()
        rec['health'] = {'ok': h}
        rec['at_end'] = datetime.datetime.now().isoformat()
        record(rec)
        append_progress(rec)
        if not h:
            fail(rec, 'health failed', 10)
        print('chunk %s DONE' % tag, flush=True)

    print('DRIVER_DONE %s' % ','.join(tags), flush=True)


if __name__ == '__main__':
    main()
