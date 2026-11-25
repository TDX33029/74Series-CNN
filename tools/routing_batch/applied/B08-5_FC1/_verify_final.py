#!/usr/bin/env python3
"""Read-only final verification for B08-5_FC1: DRC stats, target nets, fixed objects."""
import json
import collections
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(ROOT, '_before.json')
AFTER = os.path.join(ROOT, '_after_chunks.json')
DRC0 = os.path.join(ROOT, '_before_drc.json')
DRC1 = os.path.join(ROOT, '_final_chunks_drc.json')
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-5_FC1\chunks\manifest.json'

EXCLUDE = {'GND', '+5V', '+VLED'}


def out(s):
    sys.stdout.buffer.write((s + '\n').encode('utf-8', 'replace'))


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def stat_drc(path):
    d = json.load(open(path, encoding='utf-8'))
    v = d['violations']
    counts = collections.Counter(x.get('rule') for x in v)
    sig = [x for x in v if x.get('rule') == 'Connection Error' and x.get('net', '').split('/')[-1] not in EXCLUDE]
    sig_nets = collections.Counter(x.get('net') for x in sig)
    clr = [x for x in v if x.get('rule') == 'Clearance Error']
    return {
        'total': d['total'], 'passed': d['passed'], 'counts': dict(counts),
        'signal_unconnected': len(sig), 'signal_nets': len(sig_nets),
        'signal_net_counts': dict(sig_nets),
        'power': sum(1 for x in v if x.get('rule') == 'Connection Error' and x.get('net', '').split('/')[-1] in EXCLUDE),
        'clearance': len(clr),
        'clearance_by_rule': dict(collections.Counter(x.get('ruleName') or x.get('objType') for x in clr)),
        'clearance_nets': dict(collections.Counter(x.get('net') for x in clr)),
        'clearance_details': [(x.get('net'), x.get('objType'), x.get('ruleName'), x.get('x'), x.get('y'), x.get('message')) for x in clr],
        'other_rules': [(x.get('rule'), x.get('net'), x.get('message')) for x in v if x.get('rule') not in ('Connection Error', 'Clearance Error')],
    }


def main():
    b = json.load(open(BEFORE, encoding='utf-8'))
    a = json.load(open(AFTER, encoding='utf-8'))
    m = json.load(open(MANIFEST, encoding='utf-8'))
    nets = [n for c in m for n in c['nets']]

    out('=== DRC ===')
    s0 = stat_drc(DRC0)
    s1 = stat_drc(DRC1)
    for k in ['total', 'counts', 'signal_unconnected', 'signal_nets', 'power', 'clearance', 'clearance_by_rule', 'clearance_nets']:
        out('%s: before=%s after=%s' % (k, s0[k], s1[k]))
    out('remaining signal unconnected nets (%d):' % len(s1['signal_net_counts']))
    for n, c in sorted(s1['signal_net_counts'].items(), key=lambda x: -x[1]):
        out('  %s %d' % (n, c))
    out('clearance details after:')
    for d in s1['clearance_details']:
        out('  ' + json.dumps(d, ensure_ascii=False))
    out('other rules after:')
    for d in s1['other_rules']:
        out('  ' + json.dumps(d, ensure_ascii=False))

    out('=== TARGET NETS ===')
    lines = a['copper']['lines']
    vias = a['copper']['vias']
    out('after lines=%d vias=%d' % (len(lines), len(vias)))
    missing = [n for n in nets if not any(x.get('net') == n for x in lines + vias)]
    out('target nets=%d missing copper=%d %s' % (len(nets), len(missing), missing))
    target = set(nets)
    extra = set(x.get('net') for x in lines + vias) - target
    out('non-target nets with copper=%d %s' % (len(extra), sorted(extra)[:20]))
    unconn_target = {n: c for n, c in s1['signal_net_counts'].items() if n in target}
    out('target nets with residual connection errors=%s' % json.dumps(unconn_target, ensure_ascii=False))

    out('=== FIXED OBJECTS ===')
    for k in ['components', 'outline', 'silk', 'rules']:
        out('%s before=%d/%s after=%d/%s %s' %
            (k, len(b[k]), h(b[k]), len(a[k]), h(a[k]), 'MATCH' if h(b[k]) == h(a[k]) else 'DIFF'))
    out('copperLayers before=%s after=%s' % (b['copperLayers'], a['copperLayers']))


if __name__ == '__main__':
    main()
