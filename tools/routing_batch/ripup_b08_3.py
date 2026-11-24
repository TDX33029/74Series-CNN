#!/usr/bin/env python3
"""Rip up only the named nets on B08-3_FC1 via subprocess argv (no shell path mangling).

Net names are hardcoded here (never passed through Git Bash, which rewrites
'/B08_...' into 'C:/Program Files/Git/B08_...').

Usage:
  python -I tools/routing_batch/ripup_b08_3.py chunk05 --out <result.json>
  python -I tools/routing_batch/ripup_b08_3.py <net>... --out <result.json>
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = 'd82d98c0-1c08-4c1f-909f-aea07ffd209f'  # new window after chunk20 disconnect recover
DOC = '02934d45a8fe13ce'

CHUNK05 = [
    '/B08_S09_FC1/FC_A0_5',
    '/B08_S09_FC1/FC_B1_1',
]

CHUNK20 = [
    '/B08_S09_FC1/FC_A0_D4',
    '/B08_S09_FC1/FC_A0_D6',
    '/B08_S09_FC1/FC_B0_D5',
    '/B08_S09_FC1/FC_B0_D6',
    '/B08_S09_FC1/FC_B1_D0',
    '/B08_S09_FC1/FC_B1_D5',
]

args = sys.argv[1:]
if '--out' in args:
    i = args.index('--out')
    out = args[i + 1]
    del args[i:i + 2]
else:
    out = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-3_FC1',
                       'chunk_logs', 'ripup_result.json')
nets = CHUNK05 if args == ['chunk05'] else (CHUNK20 if args == ['chunk20'] else args)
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
