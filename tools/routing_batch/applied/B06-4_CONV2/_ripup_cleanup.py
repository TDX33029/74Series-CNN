#!/usr/bin/env python3
"""Rip up exactly ONE violating net on B06-4_CONV2 via subprocess argv.

Avoids Git Bash mangling of /B06_... net names. Verifies the target net matches
uniquely in the fresh dump and in the 131-net manifest BEFORE any write.

Usage: python -I tools/routing_batch/applied/B06-4_CONV2/_ripup_cleanup.py [--dry-run]
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B06-4_CONV2')
WINDOW = 'f207b44c-76a8-42e8-8607-a03725995795'
PROJECT = '74CNN-BRD'
DOC = '8b2be0a7c5d0d05d'
TARGET = '/B06_S08_CONV2/C2_ADD_SEL1'
MANIFEST = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', 'B06-4_CONV2',
                        'chunks', 'manifest.json')
FRESH_DUMP = os.path.join(BASE, '_before_cleanup.json')


def emit(s):
    sys.stdout.write(s + '\n')
    sys.stdout.flush()


# --- Precondition: unique net-name match in the fresh dump ---
dump = json.load(open(FRESH_DUMP, encoding='utf-8'))
cu = dump['copper']
all_nets = {x.get('net', '') for x in (cu['lines'] + cu['vias'] + cu.get('arcs', []))}
matches = sorted(n for n in all_nets if n == TARGET)
similar = sorted(n for n in all_nets if 'ADD_SEL1' in n)
t_lines = sum(1 for x in cu['lines'] if x.get('net') == TARGET)
t_vias = sum(1 for x in cu['vias'] if x.get('net') == TARGET)
manifest = json.load(open(MANIFEST, encoding='utf-8'))
manifest_nets = [n for c in manifest for n in c['nets']]
m_count = manifest_nets.count(TARGET)
emit('FRESH DUMP: window=%s doc=%s identityVerified=%s' % (
    dump.get('capture', {}).get('windowId'), dump.get('capture', {}).get('documentUuid'),
    dump.get('capture', {}).get('identityVerified')))
emit('TARGET exact matches=%s similar=%s lines=%d vias=%d manifest_occurrences=%d' % (
    matches, similar, t_lines, t_vias, m_count))
assert matches == [TARGET], matches
assert similar == [TARGET], similar
assert t_lines > 0 or t_vias > 0, 'target has no copper'
assert m_count == 1, m_count
assert len(manifest_nets) == 131 and len(set(manifest_nets)) == 131
emit('PRECONDITION: PASS (unique match, 131-net manifest intact)')

# --- Strict argv construction; one --net only ---
argv = ['easyeda', 'pcb', 'rip-up',
        '--window', WINDOW, '--project', PROJECT, '--doc', DOC,
        '--net', TARGET]
assert argv[:9] == ['easyeda', 'pcb', 'rip-up', '--window', WINDOW,
                    '--project', PROJECT, '--doc', DOC], argv[:9]
assert argv[9:11] == ['--net', TARGET], argv[9:11]
assert len(argv) == 11 and argv.count('--net') == 1, argv
assert argv[10].startswith('/B06_S08_CONV2/'), argv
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
          'stdout': r.stdout or '', 'stderr': r.stderr or '',
          'precondition': {'exact_matches': matches, 'similar': similar,
                           'lines': t_lines, 'vias': t_vias,
                           'manifest_occurrences': m_count}}
with open(os.path.join(BASE, '_cleanup_ripup_result.json'), 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
sys.exit(r.returncode)
