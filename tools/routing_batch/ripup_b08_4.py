#!/usr/bin/env python3
"""Rip up only the named nets on B08-4_FC1 via subprocess argv (no shell path mangling).

Net names are hardcoded here (never passed through Git Bash, which rewrites
'/B08_...' into 'C:/Program Files/Git/B08_...').

Usage:
  python -I tools/routing_batch/ripup_b08_4.py chunk11 --out <result.json> [--window <W>]
  python -I tools/routing_batch/ripup_b08_4.py <net>... --out <result.json> [--window <W>]
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
W = '0b6ca250-23d5-48bb-b36e-ab17830e6e8a'  # new window after chunk23 force-recover
DOC = 'bee5fd029b4385d7'

CHUNK11 = [
    '/B08_S09_FC1/FC_BYTE1',
    '/B08_S09_FC1/FC_INDEX4',
    '/B08_S09_FC1/FC_NEURON9_LO_N',
]

CHUNK18 = [
    '/B08_S09_FC1/FC_MX1_4',
    '/B08_S09_FC1/FC_N400_4',
    '/B08_S09_FC1/FC_N400_6',
    '/B08_S09_FC1/FC_NW5',
    '/B08_S09_FC1/FC_OUT_ADDR4',
    '/B08_S09_FC1/FC_PSUM1',
    '/B08_S09_FC1/FC_PSUM3',
    '/B08_S09_FC1/FC_W_ADDR2',
]

CHUNK23 = [
    '/B08_S09_FC1/FC_ACC_LD',
    '$2N2379',
    '$2N2378',
    '$2N2437',
    '$2N2439',
    '$2N2458',
    '$2N2472',
    '$2N2388',
    'FC1_ADDR2',
    'FC1_ADDR1',
    '/B08_S09_FC1/FC_W_ADDR1',
    '/B08_S09_FC1/FC_FCOUT2_0',
    '/B08_S09_FC1/FC_FCOUT2_6',
    'FC1_ADDR6',
    '$2N2451',
    '$4N90',
    '$2N2365',
]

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
    out = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-4_FC1',
                       'chunk_logs', 'ripup_result.json')
nets = CHUNK11 if args == ['chunk11'] else (CHUNK18 if args == ['chunk18'] else (CHUNK23 if args == ['chunk23'] else args))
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
