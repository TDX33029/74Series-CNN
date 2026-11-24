#!/usr/bin/env python3
"""Sequential chunk placer for B08-1_FC1. Usage: python -I run_chunks_b08_1.py <start> <end>"""
import datetime
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '279a74cc-15c7-4567-a465-2e3e2fbbbbb3'
PU = '86c1d8c59be2462ebb49fab075a5c297'
DOC = '4f81754cd74e0db5'
LM = '0=1,1=2,2=15,3=16,4=17,5=18'
LOG = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-1_FC1', 'chunk_logs')
PROG = os.path.join(LOG, 'progress.jsonl')
COMMON = ['--project', '74CNN-BRD', '--doc', DOC, '--window', W]
PLAN_ARGS = ['--project-uuid', PU, '--layer-map', LM] + COMMON
APPLY_TIMEOUT = 1800
OTHER_TIMEOUT = 600


def safe(s):
    return (s or '').encode('ascii', 'replace').decode('ascii')


def run(args, timeout):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout)
    return p.returncode, p.stdout or '', p.stderr or ''


def write_log(name, out, err):
    with open(os.path.join(LOG, name), 'w', encoding='utf-8') as f:
        f.write(out)
    with open(os.path.join(LOG, name.replace('.json', '.stderr')), 'w', encoding='utf-8') as f:
        f.write(err)


def status(tag, data):
    with open(os.path.join(LOG, 'chunk_%s_status.json' % tag), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def health():
    c, o, e = run(['easyeda', 'health'], 120)
    try:
        d = json.loads(o[o.index('{'):o.rindex('}') + 1])
        ws = d['found']['raw']['windows']
        return bool(ws) and any(w['windowId'] == W for w in ws), [w['windowId'] for w in ws]
    except Exception as ex:
        return False, 'parse-error:%s' % ex


def fail(tag, reason, rec, code):
    rec['failed'] = reason
    rec['at_end'] = datetime.datetime.now().isoformat()
    status(tag, rec)
    with open(PROG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print('STOP chunk %s: %s' % (tag, safe(reason)), flush=True)
    sys.exit(code)


def main():
    start, end = int(sys.argv[1]), int(sys.argv[2])
    print('DRIVER start=%d end=%d apply_timeout=%d' % (start, end, APPLY_TIMEOUT), flush=True)
    for i in range(start, end + 1):
        tag = '%02d' % i
        plan = 'tools/routing_batch/plans/B08-1_FC1/chunks/chunk_%s.json' % tag
        rec = {'chunk': tag, 'at': datetime.datetime.now().isoformat(), 'run': 'run_chunks_b08_1.py'}
        status(tag, rec)

        c, o, e = run(['python', '-I', 'tools/routing_batch/_selfcheck/check_plan2.py', plan], 120)
        write_log('chunk_%s_selfcheck.log' % tag, o + e, '')
        ok = c == 0 and 'RESULT: PASS' in o
        rec['selfcheck'] = {'exit': c, 'pass': ok}
        status(tag, rec)
        if not ok:
            fail(tag, 'selfcheck failed', rec, 2)
        print('chunk %s selfcheck PASS' % tag, flush=True)

        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS + ['--dry-run']
        c, o, e = run(cmd, APPLY_TIMEOUT)
        write_log('chunk_%s_dryrun.json' % tag, o, e)
        try:
            dr = json.loads(o)
        except Exception:
            dr = {}
        rec['dryrun'] = {'exit': c, 'ok': dr.get('ok'), 'dryRun': dr.get('dryRun'),
                         'created': [dr.get('linesCreated'), dr.get('viasCreated')],
                         'deleted': [dr.get('linesDeleted'), dr.get('viasDeleted')],
                         'otherNetsIntact': dr.get('otherNetsIntact'), 'nets': dr.get('replaceNets')}
        status(tag, rec)
        if c != 0 or dr.get('ok') is not True or dr.get('dryRun') is not True or dr.get('otherNetsIntact') is not True:
            fail(tag, 'dry-run failed', rec, 3)
        print('chunk %s dryrun ok created=%s' % (tag, rec['dryrun']['created']), flush=True)

        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS
        c, o, e = run(cmd, APPLY_TIMEOUT)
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
                        'nets': ap.get('replaceNets'), 'mismatches': ap.get('mismatches')}
        status(tag, rec)
        if c != 0 or ap.get('ok') is not True or ap.get('reconciled') is not True or ap.get('otherNetsIntact') is not True:
            h, hw = health()
            rec['health_at_failure'] = {'ok': h, 'windows': hw}
            fail(tag, 'apply failed: exit=%s ok=%s reconciled=%s' % (c, ap.get('ok'), ap.get('reconciled')), rec, 4)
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
        status(tag, rec)
        if c != 0 or not saved:
            fail(tag, 'save failed', rec, 5)

        h, hw = health()
        rec['health'] = {'ok': h, 'windows': hw}
        rec['at_end'] = datetime.datetime.now().isoformat()
        status(tag, rec)
        with open(PROG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        if not h:
            fail(tag, 'health failed', rec, 6)
        print('chunk %s SAVED health=ok' % tag, flush=True)

    print('DRIVER_DONE %d-%d' % (start, end), flush=True)


if __name__ == '__main__':
    main()
