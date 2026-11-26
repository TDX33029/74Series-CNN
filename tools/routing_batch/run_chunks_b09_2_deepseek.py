#!/usr/bin/env python3
"""Sequential chunk applier for B09-2_FC2 DeepSeek plan (18 chunks).

Usage: python -I tools/routing_batch/run_chunks_b09_2_deepseek.py <tag> [<tag> ...]

Iron rules enforced here:
  - ONLY `easyeda pcb plan-apply` (explicit coordinate queues); no autoroute / route-short
  - strict serial, one chunk at a time, single process, never concurrent
  - every EDA command carries --window / --project; writes also carry --doc
  - explicit --project-uuid and --layer-map on plan-apply
  - selfcheck PASS -> dry-run -> formal apply -> (ok & reconciled & otherNetsIntact) -> save -> health
  - stop immediately on any failure; never save a chunk that failed reconciliation
"""
import datetime
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = os.environ.get('B092_W') or '5adf5b61-e21f-4f17-824f-174e98216f78'
PU = '86c1d8c59be2462ebb49fab075a5c297'
DOC = '4712cbb3e3f11a83'
BOARD = 'B09-2_FC2'
LM = '0=1,1=2,2=15,3=16,4=17,5=18'
PLANDIR = 'tools/routing_batch/plans/%s/chunks' % BOARD
LOG = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD, 'deepseek_logs')
PROG = os.path.join(LOG, 'progress_deepseek.jsonl')
COMMON = ['--project', '74CNN-BRD', '--doc', DOC, '--window', W]
PLAN_ARGS = ['--project-uuid', PU, '--layer-map', LM] + COMMON
APPLY_TIMEOUT = 1800
OTHER_TIMEOUT = 900
MANIFEST = os.path.join(ROOT, PLANDIR, 'manifest.json')

os.makedirs(LOG, exist_ok=True)


def safe(s):
    return (s or '').encode('ascii', 'replace').decode('ascii')


def run(args, timeout):
    env = dict(os.environ)
    env['MSYS_NO_PATHCONV'] = '1'
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout, env=env)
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
    c, o, e = run(['easyeda', 'health'], 180)
    try:
        d = json.loads(o[o.index('{'):o.rindex('}') + 1])
        ws = d['found']['raw']['windows']
        cur = [w for w in ws if w['windowId'] == W]
        if not cur:
            return False, {'windows': [w['windowId'] for w in ws]}
        ctx = cur[0].get('context') or {}
        return (ctx.get('documentUuid') == DOC or ctx.get('projectUuid') == PU), \
            {'windows': [w['windowId'] for w in ws], 'documentUuid': ctx.get('documentUuid')}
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
    tags = sys.argv[1:]
    if not tags:
        raise SystemExit('usage: run_chunks_b09_2_deepseek.py <tag> [<tag> ...]')
    manifest = json.load(open(MANIFEST, encoding='utf-8'))
    expected = {'%02d' % (i + 1): c for i, c in enumerate(manifest)}
    for t in tags:
        if t not in expected:
            sp = os.path.join(ROOT, PLANDIR, 'chunk_%s.json' % t)
            expected[t] = {'nets': [n.get('net') for n in json.load(open(sp, encoding='utf-8'))]}
    print('DRIVER board=%s tags=%s apply_timeout=%d W=%s DOC=%s' %
          (BOARD, ','.join(tags), APPLY_TIMEOUT, W, DOC), flush=True)

    for tag in tags:
        plan = '%s/chunk_%s.json' % (PLANDIR, tag)
        rec = {'chunk': tag, 'board': BOARD, 'window': W, 'doc': DOC,
               'at': datetime.datetime.now().isoformat(),
               'run': 'run_chunks_b09_2_deepseek.py', 'plan': plan}
        status(tag, rec)

        # 0) manifest guard
        try:
            chunk_plan = json.load(open(os.path.join(ROOT, plan), encoding='utf-8'))
            plan_nets = [n.get('net') for n in chunk_plan]
            mani_nets = expected[tag]['nets']
            rec['plan_guard'] = {'plan_nets': plan_nets, 'manifest_nets': mani_nets,
                                 'match': plan_nets == mani_nets}
            status(tag, rec)
            if plan_nets != mani_nets:
                fail(tag, 'plan nets != manifest nets', rec, 2)
        except SystemExit:
            raise
        except Exception as ex:
            fail(tag, 'plan guard error: %s' % ex, rec, 2)

        # 1) offline selfcheck
        c, o, e = run(['python', '-I', 'tools/routing_batch/_selfcheck/check_plan2.py', plan],
                      OTHER_TIMEOUT)
        write_log('chunk_%s_selfcheck.log' % tag, o + e, '')
        ok = c == 0 and 'RESULT: PASS' in o
        rec['selfcheck'] = {'exit': c, 'pass': ok}
        status(tag, rec)
        if not ok:
            fail(tag, 'selfcheck failed', rec, 2)
        print('chunk %s selfcheck PASS' % tag, flush=True)

        # 2) dry-run (read-only)
        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS + ['--dry-run']
        try:
            c, o, e = run(cmd, APPLY_TIMEOUT)
        except subprocess.TimeoutExpired:
            fail(tag, 'dry-run TIMEOUT >%ds' % APPLY_TIMEOUT, rec, 3)
        write_log('chunk_%s_dryrun.json' % tag, o, e)
        try:
            dr = json.loads(o)
        except Exception:
            dr = {}
        rec['dryrun'] = {'exit': c, 'ok': dr.get('ok'), 'dryRun': dr.get('dryRun'),
                         'created': [dr.get('linesCreated'), dr.get('viasCreated')],
                         'deleted': [dr.get('linesDeleted'), dr.get('viasDeleted')],
                         'otherNetsIntact': dr.get('otherNetsIntact'),
                         'nets': dr.get('replaceNets')}
        status(tag, rec)
        if c != 0 or dr.get('ok') is not True or dr.get('dryRun') is not True \
                or dr.get('otherNetsIntact') is not True:
            fail(tag, 'dry-run failed: exit=%s ok=%s dryRun=%s otherNetsIntact=%s %s' %
                 (c, dr.get('ok'), dr.get('dryRun'), dr.get('otherNetsIntact'), e[:300]), rec, 3)
        if sorted(dr.get('replaceNets') or []) != sorted(plan_nets):
            fail(tag, 'dry-run replaceNets mismatch vs manifest', rec, 3)
        print('chunk %s dryrun ok created=%s' % (tag, rec['dryrun']['created']), flush=True)

        # 3) formal apply
        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan] + PLAN_ARGS
        try:
            c, o, e = run(cmd, APPLY_TIMEOUT)
        except subprocess.TimeoutExpired:
            fail(tag, 'apply TIMEOUT >%ds (no save)' % APPLY_TIMEOUT, rec, 4)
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
                        'mismatches': str(ap.get('mismatches'))[:1200]}
        status(tag, rec)
        if c != 0 or ap.get('ok') is not True or ap.get('reconciled') is not True \
                or ap.get('otherNetsIntact') is not True:
            h, hw = health()
            rec['health_at_failure'] = {'ok': h, 'windows': hw}
            fail(tag, 'apply failed: exit=%s ok=%s reconciled=%s mismatches=%s' %
                 (c, ap.get('ok'), ap.get('reconciled'), str(ap.get('mismatches'))[:400]), rec, 4)
        print('chunk %s APPLY ok reconciled created=%s nets=%d' %
              (tag, rec['apply']['created'], len(ap.get('replaceNets') or [])), flush=True)

        # 4) save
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

        # 5) health
        h, hw = health()
        rec['health'] = {'ok': h, 'windows': hw}
        rec['at_end'] = datetime.datetime.now().isoformat()
        status(tag, rec)
        with open(PROG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        if not h:
            fail(tag, 'health failed: %s' % hw, rec, 6)
        print('chunk %s SAVED health=ok' % tag, flush=True)

    print('DRIVER_DONE %s' % ','.join(tags), flush=True)


if __name__ == '__main__':
    main()
