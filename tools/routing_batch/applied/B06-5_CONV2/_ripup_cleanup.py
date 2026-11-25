#!/usr/bin/env python3
"""Rip up exactly the 6 violating nets on B06-5_CONV2 via subprocess argv.

Avoids Git Bash mangling of /B06_... net names. Verifies each target net
matches uniquely in the fresh dump and in the 185-net manifest BEFORE any
write. Uses one subprocess call with repeated --net argv entries (no shell).

Usage: python -I _ripup_cleanup.py [--dry-run]
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B06-5_CONV2')
WINDOW = '90e25c0d-fd1b-40f5-8159-62668a3751d9'
PROJECT = '74CNN-BRD'
DOC = '8f37d401e8303546'
TARGETS = [
    '/B06_S08_CONV2/C2_MX1_9',
    '/B06_S08_CONV2/C2_SP_LAST',
    '/B06_S08_CONV2/C2_T1_4',
    '/B06_S08_CONV2/C2_T1_6',
    '/B06_S08_CONV2/C2_WA_C0',
    'C2_ACC17',
]
MANIFEST = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', 'B06-5_CONV2',
                        'chunks', 'manifest.json')
FRESH_DUMP = os.path.join(BASE, '_before_cleanup.json')


def emit(s):
    sys.stdout.write(s + '\n')
    sys.stdout.flush()


# --- Precondition: each target net name matches uniquely in the fresh dump ---
dump = json.load(open(FRESH_DUMP, encoding='utf-8'))
cu = dump['copper']
all_nets = {x.get('net', '') for x in (cu['lines'] + cu['vias'] + cu.get('arcs', []))}
manifest = json.load(open(MANIFEST, encoding='utf-8'))
manifest_nets = [n for c in manifest for n in c['nets']]
manifest_targets = [n for n in manifest_nets if n in TARGETS]
emit('FRESH DUMP: window=%s doc=%s identityVerified=%s' % (
    dump.get('capture', {}).get('windowId'), dump.get('capture', {}).get('documentUuid'),
    dump.get('capture', {}).get('identityVerified')))
emit('MANIFEST: total=%d unique=%d target occurrences=%s' % (
    len(manifest_nets), len(set(manifest_nets)), manifest_targets))
assert len(manifest_nets) == 185 and len(set(manifest_nets)) == 185
assert set(manifest_targets) == set(TARGETS) and len(manifest_targets) == 6, manifest_targets

pre = {}
for t in TARGETS:
    exact = sorted(n for n in all_nets if n == t)
    similar = sorted(n for n in all_nets if t in n or n in t)
    lines = sum(1 for x in cu['lines'] if x.get('net') == t)
    vias = sum(1 for x in cu['vias'] if x.get('net') == t)
    pre[t] = {'exact': exact, 'similar': similar, 'lines': lines, 'vias': vias}
    emit('NET %s: exact=%s similar=%s lines=%d vias=%d' % (t, exact, similar, lines, vias))
    assert exact == [t], (t, exact)
    assert lines > 0 or vias > 0, t
emit('PRECONDITION: PASS (all 6 names unique, 185-net manifest intact)')

# --- Strict argv construction: 6 repeated --net entries in one call ---
argv = ['easyeda', 'pcb', 'rip-up', '--window', WINDOW,
        '--project', PROJECT, '--doc', DOC]
for t in TARGETS:
    argv += ['--net', t]
assert argv[:9] == ['easyeda', 'pcb', 'rip-up', '--window', WINDOW,
                    '--project', PROJECT, '--doc', DOC], argv[:9]
assert argv[9:] == [x for t in TARGETS for x in ('--net', t)], argv[9:]
assert argv.count('--net') == 6, argv
assert all(not x.startswith('C:/') for x in argv), argv
emit('VERIFIED ARGV: ' + json.dumps(argv, ensure_ascii=False))

if '--dry-run' in sys.argv[1:]:
    emit('dry-run: no write executed')
    raise SystemExit(0)

r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                   encoding='utf-8', errors='replace', timeout=600)
emit('EXIT: %d' % r.returncode)
emit('STDOUT:\n' + (r.stdout or ''))
emit('STDERR:\n' + (r.stderr or ''))

result = {'argv': argv, 'returncode': r.returncode,
          'stdout': r.stdout or '', 'stderr': r.stderr or '', 'precondition': pre}
with open(os.path.join(BASE, '_cleanup_ripup_result.json'), 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
sys.exit(r.returncode)
