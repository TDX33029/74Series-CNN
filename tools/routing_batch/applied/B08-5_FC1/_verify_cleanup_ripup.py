#!/usr/bin/env python3
"""Pre-save verification: 3 target nets removed; other 146 nets byte-identical.

Compares per-net copper (lines/vias) hashes between the pre-cleanup backup
snapshot and the fresh post-rip-up dump. Fixed objects must hash MATCH.
"""
import collections
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(HERE, '_before_cleanup.json')
AFTER = os.path.join(HERE, '_after_ripup_verify.json')
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-5_FC1\chunks\manifest.json'
TARGETS = ['$2N2392', '/B08_S09_FC1/FC_POINT_LAST', 'FC1_REQ_START']


def emit(s):
    sys.stdout.buffer.write((s + '\n').encode('utf-8', 'replace'))
    sys.stdout.flush()


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def copper_nets(d):
    c = d['copper']
    out = collections.defaultdict(lambda: {'lines': [], 'vias': []})
    for x in c['lines']:
        out[x.get('net')]['lines'].append(x)
    for x in c['vias']:
        out[x.get('net')]['vias'].append(x)
    return out


def main():
    b = json.load(open(BEFORE, encoding='utf-8'))
    a = json.load(open(AFTER, encoding='utf-8'))
    nets = [n for c in json.load(open(MANIFEST, encoding='utf-8')) for n in c['nets']]
    expect = [n for n in nets if n not in TARGETS]
    assert len(nets) == 149 and len(expect) == 146

    cb, ca = copper_nets(b), copper_nets(a)
    bad = []

    emit('=== TARGET NETS (must be 0 copper) ===')
    for t in TARGETS:
        x = ca.get(t, {'lines': [], 'vias': []})
        emit('%r: before lines=%d vias=%d | after lines=%d vias=%d %s' % (
            t, len(cb.get(t, {}).get('lines', [])), len(cb.get(t, {}).get('vias', [])),
            len(x['lines']), len(x['vias']), 'OK' if not x['lines'] and not x['vias'] else 'FAIL'))
        if x['lines'] or x['vias']:
            bad.append('target %r has residual copper' % t)

    emit('=== OTHER 146 NETS (per-net lines/vias hash) ===')
    diffs = []
    for n in expect:
        bb, aa = cb.get(n, {'lines': [], 'vias': []}), ca.get(n, {'lines': [], 'vias': []})
        if h(bb) != h(aa):
            diffs.append((n, len(bb['lines']), len(bb['vias']), len(aa['lines']), len(aa['vias'])))
    emit('hashed=%d mismatches=%d' % (len(expect), len(diffs)))
    for row in diffs[:20]:
        emit('  DIFF ' + json.dumps(row, ensure_ascii=False))
    if diffs:
        bad.append('%d other nets hash mismatch' % len(diffs))

    emit('=== EXTRA NETS (must be none) ===')
    extra = set(ca) - set(nets)
    emit('nets with copper after=%d extra=%r' % (len(ca), sorted(extra)))
    if extra:
        bad.append('extra nets with copper')

    emit('=== FIXED OBJECTS ===')
    for k in ['components', 'outline', 'silk', 'rules']:
        ok = h(b[k]) == h(a[k])
        emit('%s before=%d/%s after=%d/%s %s' % (
            k, len(b[k]), h(b[k]), len(a[k]), h(a[k]), 'MATCH' if ok else 'DIFF'))
        if not ok:
            bad.append('fixed object %s hash mismatch' % k)
    emit('copperLayers before=%s after=%s' % (b['copperLayers'], a['copperLayers']))
    if b['copperLayers'] != a['copperLayers']:
        bad.append('copperLayers changed')

    emit('=== COUNTS ===')
    emit('lines before=%d after=%d ; vias before=%d after=%d' % (
        len(b['copper']['lines']), len(a['copper']['lines']),
        len(b['copper']['vias']), len(a['copper']['vias'])))
    emit('VERDICT: ' + ('PASS' if not bad else 'FAIL ' + json.dumps(bad, ensure_ascii=False)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
