#!/usr/bin/env python3
"""Serial chunk placer for B10-2_ARGMAX (35 pre-cut chunks).

Iron rules enforced:
  - only `pcb plan-apply` (explicit coordinate queues); no autoroute / route-short
  - strict manifest order, one chunk at a time, one apply process at a time
  - explicit --layer-map + --project-uuid on every plan-apply
  - every EDA command carries --window / --project; writes carry --doc
  - 1800 s timeout on selfcheck / dry-run / apply
  - stop immediately on any failure / degraded writeHealth; never save a partial write
"""
import datetime
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BOARD = 'B10-2_ARGMAX'
DOC = 'fbb1615f3c6c77ed'
PU = '86c1d8c59be2462ebb49fab075a5c297'
LM = '0=1,1=2,2=15,3=16,4=17,5=18'
PLANDIR = 'tools/routing_batch/plans/%s/chunks' % BOARD
LOG = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD, 'chunk_logs')
PROG = os.path.join(LOG, 'progress.jsonl')
MANIFEST = os.path.join(ROOT, PLANDIR, 'manifest.json')
W_FILE = os.path.join(LOG, 'current_window.txt')
APPLY_TIMEOUT = 1800
OTHER_TIMEOUT = 600
COMMON = ['--project', '74CNN-BRD', '--doc', DOC]
MANIFEST_DATA = json.load(open(MANIFEST, encoding='utf-8'))
CUM_BY_TAG = {'%02d' % (i + 1): sum(len(c['nets']) for c in MANIFEST_DATA[:i + 1])
              for i in range(len(MANIFEST_DATA))}


def w():
    return open(W_FILE, encoding='utf-8').read().strip()


def run(args, timeout):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout,
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    return p.returncode, p.stdout or '', p.stderr or ''


def parse_json(s):
    i = s.find('{')
    j = s.rfind('}')
    if i < 0 or j <= i:
        return {}
    try:
        return json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception:
        return {}


def write_log(name, out):
    with open(os.path.join(LOG, name), 'w', encoding='utf-8') as f:
        f.write(out)


def progress(rec):
    with open(PROG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def status(tag, data):
    with open(os.path.join(LOG, 'chunk_%s_status.json' % tag), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def health():
    c, o, e = run(['easyeda', 'health', '--project', '74CNN-BRD'], OTHER_TIMEOUT)
    d = parse_json(o)
    try:
        wh = d['found']['raw'].get('writeHealth', {}).get(DOC) or {}
        ws = d['found']['raw'].get('windows', [])
        cur = [x for x in ws if x['windowId'] == w()]
        ctx = (cur[0].get('context') or {}) if cur else {}
        degraded = bool(wh.get('degraded')) or (wh.get('failureRate') == 1 and wh.get('samples', 0) >= 3)
        return {
            'ok': bool(cur) and ctx.get('documentUuid') == DOC and not degraded,
            'windows': [x['windowId'] for x in ws],
            'doc': ctx.get('documentUuid'), 'degraded': degraded,
            'writeHealth': wh,
        }
    except Exception as ex:
        return {'ok': False, 'reason': 'parse-error:%s' % ex}


def fail(tag, reason, rec, code):
    rec['result'] = 'FAIL'
    rec['failed'] = reason
    rec['at_end'] = datetime.datetime.now().isoformat(timespec='seconds')
    status(tag, rec)
    progress(rec)
    print('STOP chunk %s: %s' % (tag, reason), flush=True)
    sys.exit(code)


def main():
    tags = sys.argv[1:] or ['%02d' % i for i in range(1, 36)]
    print('DRIVER board=%s tags=%s apply_timeout=%d W=%s DOC=%s' %
          (BOARD, ','.join(tags), APPLY_TIMEOUT, w(), DOC), flush=True)
    for tag in tags:
        if tag.startswith('split:'):
            # split plan: plan file lives in chunk_logs, tag form split:16_01
            base, seq = tag.split(':')[1].split('_')
            plan_name = 'chunk_%s_split_%s.json' % (base, seq)
            plan = 'tools/routing_batch/applied/%s/chunk_logs/%s' % (BOARD, plan_name)
            plan_abs = os.path.join(ROOT, plan)
            nets = [n.get('net') for n in json.load(open(plan_abs, encoding='utf-8'))]
            mani = {'nets': nets, 'lines': 0, 'vias': 0}
            # cumulative: previous completed batches + this split's nets; computed at runtime
            prev = CUM_BY_TAG['%02d' % (int(base) - 1)]
            # count already-completed splits of this base from progress
            done = 0
            if os.path.exists(PROG):
                for ln in open(PROG, encoding='utf-8'):
                    try:
                        o = json.loads(ln)
                        if o.get('result') == 'PASS' and o.get('chunk', '').startswith('split:%s_' % base):
                            done += o.get('nets', 0)
                    except Exception:
                        pass
            cum = prev + done + len(nets)
        else:
            plan = '%s/chunk_%s.json' % (PLANDIR, tag)
            plan_abs = os.path.join(ROOT, plan)
            nets = [n.get('net') for n in json.load(open(plan_abs, encoding='utf-8'))]
            mani = MANIFEST_DATA[int(tag) - 1]
            cum = CUM_BY_TAG[tag]
        rec = {'ts': datetime.datetime.now().isoformat(timespec='seconds'), 'chunk': tag,
               'board': BOARD, 'window': w(), 'doc': DOC, 'nets': len(nets),
               'net_names': nets, 'cumulative_nets': cum, 'attempt': 1}
        status(tag, rec)
        print('===== chunk %s nets=%d W=%s =====' % (tag, len(nets), rec['window']), flush=True)

        # 0) plan guard against manifest
        if nets != mani['nets']:
            fail(tag, 'plan nets != manifest nets', rec, 2)

        # 1) selfcheck
        c, o, e = run(['python', '-I', 'tools/routing_batch/_selfcheck/check_plan2.py', plan], APPLY_TIMEOUT)
        write_log('chunk_%s_selfcheck.log' % tag, o + e)
        ok = c == 0 and 'RESULT: PASS' in o
        rec['selfcheck'] = {'exit': c, 'pass': ok}
        status(tag, rec)
        if not ok:
            fail(tag, 'selfcheck failed', rec, 2)

        # 2) dry-run (read-only)
        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan, '--project-uuid', PU,
               '--layer-map', LM] + COMMON + ['--window', w(), '--dry-run']
        c, o, e = run(cmd, APPLY_TIMEOUT)
        write_log('chunk_%s_dryrun.log' % tag, o + e)
        dr = parse_json(o)
        rec['dryrun'] = {'exit': c, 'ok': dr.get('ok'), 'dryRun': dr.get('dryRun'),
                         'created': [dr.get('linesCreated'), dr.get('viasCreated')],
                         'deleted': [dr.get('linesDeleted'), dr.get('viasDeleted')],
                         'otherNetsIntact': dr.get('otherNetsIntact'),
                         'nets': len(dr.get('replaceNets') or [])}
        status(tag, rec)
        if (c != 0 or dr.get('ok') is not True or dr.get('dryRun') is not True
                or dr.get('otherNetsIntact') is not True):
            fail(tag, 'dry-run failed: %s' % str(dr)[:300], rec, 3)
        if sorted(dr.get('replaceNets') or []) != sorted(nets):
            fail(tag, 'dry-run replaceNets mismatch vs manifest', rec, 3)

        # 3) formal apply
        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', plan, '--project-uuid', PU,
               '--layer-map', LM] + COMMON + ['--window', w()]
        c, o, e = run(cmd, APPLY_TIMEOUT)
        write_log('chunk_%s_apply.log' % tag, o + e)
        ap = parse_json(o)
        rec['apply'] = {'exit': c, 'ok': ap.get('ok'), 'reconciled': ap.get('reconciled'),
                        'passes': ap.get('passes'),
                        'created': [ap.get('linesCreated'), ap.get('viasCreated')],
                        'deleted': [ap.get('linesDeleted'), ap.get('viasDeleted')],
                        'otherNetsIntact': ap.get('otherNetsIntact'),
                        'nets': len(ap.get('replaceNets') or []),
                        'mismatches': ap.get('mismatches')}
        status(tag, rec)
        gate = (c == 0 and ap.get('ok') is True and ap.get('reconciled') is True
                and ap.get('otherNetsIntact') is True)
        if not gate:
            h = health()
            rec['health_at_failure'] = h
            fail(tag, 'apply failed: exit=%s ok=%s reconciled=%s mismatches=%s' %
                 (c, ap.get('ok'), ap.get('reconciled'), str(ap.get('mismatches'))[:400]), rec, 4)

        # 4) save (only after ok + reconciled)
        c, o, e = run(['easyeda', 'pcb', 'save'] + COMMON + ['--window', w()], OTHER_TIMEOUT)
        write_log('chunk_%s_save.log' % tag, o + e)
        so = parse_json(o)
        saved = so.get('ok') is True and (so.get('result') or {}).get('saved') is True
        rec['save'] = {'exit': c, 'saved': saved}
        status(tag, rec)
        if c != 0 or not saved:
            fail(tag, 'save failed', rec, 5)

        # 5) health + degradation check
        h = health()
        rec['health'] = h
        rec['result'] = 'PASS'
        status(tag, rec)
        progress(rec)
        if not h['ok']:
            fail(tag, 'health failed: %s' % h, rec, 6)
        print('chunk %s SAVED cumulative_nets=%d created=%s' %
              (tag, rec['cumulative_nets'], rec['apply']['created']), flush=True)

        # milestone every 4 batches
        milestone_num = int(tag.split(':')[1].split('_')[0]) if tag.startswith('split:') else int(tag)
        if milestone_num % 4 == 0:
            progress({'kind': 'milestone', 'board': BOARD, 'window': rec['window'],
                      'through_chunk': tag, 'completed_batches': milestone_num,
                      'cumulative_nets': rec['cumulative_nets'],
                      'ts': rec['ts'], 'anomalies': []})

    print('DRIVER_DONE %s' % ','.join(tags), flush=True)


if __name__ == '__main__':
    main()
