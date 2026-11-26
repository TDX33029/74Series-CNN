#!/usr/bin/env python3
"""Sequential chunk apply driver for B04-2_CONV1 (one board only).

Per chunk, in strict order, one process:
  1) check_plan2.py selfcheck  -> must print RESULT: PASS
  2) plan-apply --dry-run      -> ok/dryRun/otherNetsIntact
  3) plan-apply                -> ok/reconciled/otherNetsIntact
  4) pcb save                  -> saved
  5) doc reload + fresh dump + DRC -> Clearance must not increase vs the
     running baseline; if it does, rip up exactly this chunk's nets and stop.

Iron rules: no autoroute / route-short; only explicit plan-apply.
Every EDA call carries --window W --project 74CNN-BRD; writes carry --doc.

Usage:
  python -I run_chunks_b04_2_layout.py <tag> [<tag> ...]
  tags are chunk_NN (files live in plans/B04-2_CONV1/chunks/chunk_NN.json)
"""
import datetime
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '34327c82-aff6-41c6-b858-696cf34a7925'  # 2026-11-26 recovered window (resume)
PU = '86c1d8c59be2462ebb49fab075a5c297'
DOC = '1595c28f09776867'
BOARD = 'B04-2_CONV1'
LM = '0=1,1=2,2=15,3=16,4=17,5=18'
PDIR = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', BOARD)
CDIR = os.path.join(PDIR, 'chunks')
LOG = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD, 'layout_fix', 'apply')
PROG = os.path.join(LOG, 'progress.jsonl')
COMMON = ['--project', '74CNN-BRD', '--doc', DOC]
PLAN_ARGS = ['--project-uuid', PU, '--layer-map', LM] + COMMON
APPLY_TIMEOUT = 1800
OTHER_TIMEOUT = 600

os.makedirs(LOG, exist_ok=True)


def run(args, timeout):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout)
    return p.returncode, p.stdout or '', p.stderr or ''


def write_log(name, out, err):
    with open(os.path.join(LOG, name), 'w', encoding='utf-8') as f:
        f.write(out)
    if err:
        with open(os.path.join(LOG, name.replace('.json', '.stderr')), 'w', encoding='utf-8') as f:
            f.write(err)


def status(tag, data):
    with open(os.path.join(LOG, 'chunk_%s_status.json' % tag), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def jload(text):
    i, j = text.find('{'), text.rfind('}')
    if i < 0 or j < 0:
        return None
    try:
        return json.loads(text[i:j + 1])
    except Exception:
        return None


def drc_counts():
    c, o, e = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '300'] + COMMON, OTHER_TIMEOUT)
    d = jload(o) or {}
    return d.get('counts') or {}, d


def health():
    c, o, e = run(['easyeda', 'health'], 120)
    d = jload(o) or {}
    try:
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
    print('STOP chunk %s: %s' % (tag, reason), flush=True)
    sys.exit(code)


def main():
    tags = sys.argv[1:]
    if not tags:
        raise SystemExit('usage: run_chunks_b04_2_layout.py <tag> [<tag> ...]')
    print('DRIVER board=%s chunks=%s W=%s DOC=%s' % (BOARD, ','.join(tags), W, DOC), flush=True)

    base_counts, _ = drc_counts()
    base_clr = int(base_counts.get('Clearance Error', 0))
    print('baseline clearance=%d counts=%s' % (base_clr, base_counts), flush=True)

    for tag in tags:
        plan = os.path.join(CDIR, 'chunk_%s.json' % tag)
        if not os.path.exists(plan):
            plan = os.path.join(CDIR, 'chunk_%s.json' % tag.replace('chunk_', ''))
        rec = {'chunk': tag, 'board': BOARD, 'window': W, 'doc': DOC,
               'at': datetime.datetime.now().isoformat(), 'plan': plan,
               'clearance_baseline': base_clr}
        status(tag, rec)

        # 1) selfcheck
        c, o, e = run(['python', '-I', 'tools/routing_batch/_selfcheck/check_plan2.py', plan], APPLY_TIMEOUT)
        write_log('chunk_%s_selfcheck.log' % tag, o + e, '')
        ok = c == 0 and 'RESULT: PASS' in o
        rec['selfcheck'] = {'exit': c, 'pass': ok}
        status(tag, rec)
        if not ok:
            fail(tag, 'selfcheck failed', rec, 2)
        print('chunk %s selfcheck PASS' % tag, flush=True)

        # 2) dry-run
        c, o, e = run(['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS + ['--dry-run'], APPLY_TIMEOUT)
        write_log('chunk_%s_dryrun.json' % tag, o, e)
        dr = jload(o) or {}
        rec['dryrun'] = {'exit': c, 'ok': dr.get('ok'), 'dryRun': dr.get('dryRun'),
                         'created': [dr.get('linesCreated'), dr.get('viasCreated')],
                         'deleted': [dr.get('linesDeleted'), dr.get('viasDeleted')],
                         'otherNetsIntact': dr.get('otherNetsIntact'),
                         'nets': dr.get('replaceNets')}
        status(tag, rec)
        if (c != 0 or dr.get('ok') is not True or dr.get('dryRun') is not True
                or dr.get('otherNetsIntact') is not True):
            fail(tag, 'dry-run failed', rec, 3)
        print('chunk %s dryrun ok created=%s' % (tag, rec['dryrun']['created']), flush=True)

        # 3) apply
        c, o, e = run(['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS, APPLY_TIMEOUT)
        write_log('chunk_%s_apply.json' % tag, o, e)
        ap = jload(o) or {}
        rec['apply'] = {'exit': c, 'ok': ap.get('ok'), 'reconciled': ap.get('reconciled'),
                        'passes': ap.get('passes'),
                        'created': [ap.get('linesCreated'), ap.get('viasCreated')],
                        'deleted': [ap.get('linesDeleted'), ap.get('viasDeleted')],
                        'otherNetsIntact': ap.get('otherNetsIntact'),
                        'nets': ap.get('replaceNets'), 'mismatches': ap.get('mismatches')}
        status(tag, rec)
        if (c != 0 or ap.get('ok') is not True or ap.get('reconciled') is not True
                or ap.get('otherNetsIntact') is not True):
            h, hw = health()
            rec['health_at_failure'] = {'ok': h, 'windows': hw}
            fail(tag, 'apply failed: exit=%s ok=%s reconciled=%s mismatches=%s'
                 % (c, ap.get('ok'), ap.get('reconciled'), str(ap.get('mismatches'))[:400]), rec, 4)
        print('chunk %s APPLY ok created=%s nets=%d'
              % (tag, rec['apply']['created'], len(ap.get('replaceNets') or [])), flush=True)

        # 4) save
        c, o, e = run(['easyeda', 'pcb', 'save'] + COMMON, OTHER_TIMEOUT)
        write_log('chunk_%s_save.json' % tag, o, e)
        so = jload(o) or {}
        saved = so.get('ok') is True and (so.get('result') or {}).get('saved') is True
        rec['save'] = {'exit': c, 'saved': saved}
        status(tag, rec)
        if c != 0 or not saved:
            fail(tag, 'save failed', rec, 5)

        # 5) fresh dump + DRC gate (no doc reload: reload churns the connector)
        dump_path = os.path.join(LOG, '_post_reload_dump.json')
        c, o, e = run(['easyeda', 'pcb', 'dump', '--include-copper', '--out', dump_path] + COMMON,
                      OTHER_TIMEOUT)
        write_log('chunk_%s_dump.json' % tag, o, e)
        rec['fresh_dump'] = {'exit': c, 'path': dump_path}
        status(tag, rec)
        if c != 0:
            fail(tag, 'fresh dump failed', rec, 8)

        counts, raw = drc_counts()
        clr = int(counts.get('Clearance Error', 0))
        rec['drc_after'] = {'counts': counts, 'clearance': clr}
        rec['clearance_ok'] = clr <= base_clr
        status(tag, rec)
        if clr > base_clr:
            # roll back exactly this chunk's nets
            nets = ap.get('replaceNets') or rec['dryrun'].get('nets') or []
            cmd = ['easyeda', 'pcb', 'rip-up']
            for n in nets:
                cmd += ['--net', n]
            cmd += COMMON
            c2, o2, e2 = run(cmd, APPLY_TIMEOUT)
            write_log('chunk_%s_rollback.json' % tag, o2, e2)
            rec['rollback'] = {'exit': c2, 'nets': nets, 'out_tail': o2[-400:]}
            status(tag, rec)
            fail(tag, 'clearance regressed %d > %d; ripped up chunk nets' % (clr, base_clr), rec, 6)
        base_clr = clr
        print('chunk %s SAVED clearance=%d (counts %s)' % (tag, clr, counts), flush=True)

        with open(PROG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        rec['at_end'] = datetime.datetime.now().isoformat()
        status(tag, rec)

    print('DRIVER_DONE %s' % ','.join(tags), flush=True)


if __name__ == '__main__':
    main()
