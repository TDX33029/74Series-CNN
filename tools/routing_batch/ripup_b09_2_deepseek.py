#!/usr/bin/env python3
"""Rip up the rejected DeepSeek nets on B09-2_FC2, chunk by chunk.

All arguments are passed as a subprocess argv list (no shell), so net names with
'/' and '$' are never mangled by Git Bash / MSYS path conversion.

Usage:
  python -I tools/routing_batch/ripup_b09_2_deepseek.py --all [--window W]
  python -I tools/routing_batch/ripup_b09_2_deepseek.py --chunk 05 [--window W]
  python -I tools/routing_batch/ripup_b09_2_deepseek.py NET [NET ...] [--window W]

Writes a JSON result per invocation to deepseek_logs/ripup_<tag>.json.
"""
import datetime
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BOARD = 'B09-2_FC2'
DOC = '4712cbb3e3f11a83'
PROJECT = '74CNN-BRD'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD)
LOG = os.path.join(BASE, 'deepseek_logs')
MANIFEST = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', BOARD, 'chunks', 'manifest.json')
NONETS = os.path.join(BASE, '_rejected_nets.json')
os.makedirs(LOG, exist_ok=True)


def run(args, timeout=1800):
    env = dict(os.environ)
    env['MSYS_NO_PATHCONV'] = '1'
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, env=env, timeout=timeout)
    return p.returncode, p.stdout or '', p.stderr or ''


def main():
    argv = sys.argv[1:]
    W = os.environ.get('B092_W') or '5adf5b61-e21f-4f17-824f-174e98216f78'
    if '--window' in argv:
        i = argv.index('--window')
        W = argv[i + 1]
        del argv[i:i + 2]

    tag = 'adhoc'
    nets = []
    if argv[:1] == ['--all']:
        tag = 'all'
        nets = json.load(open(NONETS, encoding='utf-8'))
    elif argv[:1] == ['--chunk']:
        tag = 'chunk_%s' % argv[1]
        mani = json.load(open(MANIFEST, encoding='utf-8'))
        nets = mani[int(argv[1]) - 1]['nets']
    else:
        nets = [a for a in argv if not a.startswith('--')]
        if len(nets) == 1:
            tag = 'net_%02d' % (json.load(open(NONETS, encoding='utf-8')).index(nets[0]) + 1)
    if not nets:
        raise SystemExit('no nets given')

    cmd = ['easyeda', 'pcb', 'rip-up']
    for n in nets:
        cmd += ['--net', n]
    cmd += ['--project', PROJECT, '--doc', DOC, '--window', W]

    rec = {'tag': tag, 'nets': nets, 'n_nets': len(nets), 'window': W, 'doc': DOC,
           'at': datetime.datetime.now().isoformat(), 'argv': cmd}
    print('RIPUP %s nets=%d window=%s' % (tag, len(nets), W), flush=True)
    try:
        rc, so, se = run(cmd)
    except subprocess.TimeoutExpired:
        rc, so, se = 124, '', 'TIMEOUT'
    rec['exit'] = rc
    rec['stdout'] = so[-4000:]
    rec['stderr'] = se[-2000:]
    try:
        d = json.loads(so[so.index('{'):so.rindex('}') + 1])
        rec['ok'] = d.get('ok')
        rec['result'] = d.get('result')
    except Exception:
        rec['ok'] = None
    with open(os.path.join(LOG, 'ripup_%s.json' % tag), 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print('exit=%s ok=%s result=%s' % (rc, rec.get('ok'),
                                       json.dumps(rec.get('result'), ensure_ascii=False)[:300]),
          flush=True)
    if rc != 0:
        print('STDERR:', se[-600:], flush=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
