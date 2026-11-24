#!/usr/bin/env python3
"""Rip up only the named nets on B08-5_FC1 via subprocess argv (no shell path mangling).

Usage:
  python -I tools/routing_batch/ripup_b08_5.py --chunk 12 --window <W> --out <result.json>
  python -I tools/routing_batch/ripup_b08_5.py <net>... --window <W> --out <result.json>
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '7ab99e9c-971c-461e-9240-3de77965b6db'
DOC = 'ddfb9317af5b3188'
MANIFEST = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', 'B08-5_FC1', 'chunks', 'manifest.json')

args = sys.argv[1:]
if '--window' in args:
    i = args.index('--window')
    W = args[i + 1]
    del args[i:i + 2]
if '--out' in args:
    i = args.index('--out')
    out = args[i + 1]
    del args[i:i + 2]
else:
    out = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-5_FC1',
                       'chunk_logs', 'ripup_result.json')
if args[:1] == ['--chunk']:
    tag = args[1]
    mani = json.load(open(MANIFEST, encoding='utf-8'))
    nets = mani[int(tag) - 1]['nets']
else:
    nets = args
if not nets:
    raise SystemExit('no nets given')

cmd = ['easyeda', 'pcb', 'rip-up']
for n in nets:
    cmd += ['--net', n]
cmd += ['--project', '74CNN-BRD', '--doc', DOC, '--window', W]


def emit(s):
    sys.stdout.buffer.write((s + '\n').encode('utf-8', 'replace'))
    sys.stdout.flush()


emit('RUN argv: ' + json.dumps(cmd, ensure_ascii=False))
try:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=600)
    rc, so, se = p.returncode, p.stdout or '', p.stderr or ''
except subprocess.TimeoutExpired as ex:
    rc, so, se = 124, (ex.stdout or b'').decode('utf-8', 'replace'), (ex.stderr or b'').decode('utf-8', 'replace')

emit('exit=' + str(rc))
emit('stdout: ' + so[:1500])
emit('stderr: ' + se[:1500])
with open(out, 'w', encoding='utf-8') as f:
    json.dump({'argv': cmd, 'exit': rc, 'stdout': so, 'stderr': se}, f, ensure_ascii=False, indent=2)
sys.exit(rc)
