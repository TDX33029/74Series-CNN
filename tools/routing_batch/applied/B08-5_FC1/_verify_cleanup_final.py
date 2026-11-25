#!/usr/bin/env python3
"""Independent post-save/reload verification for B08-5_FC1 cleanup.

Checks:
  1. Clearance violations == 0
  2. signal-unconnected count == baseline(98) + newly broken points of 3 nets
  3. fixed objects hash identical before/after
  4. the other 146 target nets still have 0 residual connection errors
  5. per-net copper of other 146 nets unchanged after real reload
  6. baseline Netlist Error count unchanged (1)
"""
import collections
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(HERE, '_before_cleanup.json')
AFTER = os.path.join(HERE, '_after_cleanup.json')
DRC_BEFORE = os.path.join(HERE, '_before_drc.json')       # pre-149-net baseline
DRC_CHUNKS = os.path.join(HERE, '_final_chunks_drc.json')  # 149 applied, 3 clearance
DRC_FINAL = os.path.join(HERE, '_final_cleanup_drc.json')
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-5_FC1\chunks\manifest.json'
TARGETS = ['$2N2392', '/B08_S09_FC1/FC_POINT_LAST', 'FC1_REQ_START']
EXCLUDE_POWER = {'GND', '+5V', '+VLED'}


def emit(s):
    sys.stdout.buffer.write((s + '\n').encode('utf-8', 'replace'))
    sys.stdout.flush()


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def drcstat(path):
    d = json.load(open(path, encoding='utf-8'))
    v = d['violations']
    counts = collections.Counter(x.get('rule') for x in v)
    sig = [x for x in v if x.get('rule') == 'Connection Error'
           and x.get('net', '').split('/')[-1] not in EXCLUDE_POWER]
    return {
        'total': d['total'], 'passed': d['passed'], 'counts': counts,
        'signal': len(sig),
        'sig_nets': collections.Counter(x.get('net') for x in sig),
        'clearance': counts.get('Clearance Error', 0),
        'clearance_rows': [(x.get('net'), x.get('objType'), x.get('ruleName'), x.get('message'))
                           for x in v if x.get('rule') == 'Clearance Error'],
        'netlist_error': counts.get('Netlist Error', 0),
        'other_rules': [(x.get('rule'), x.get('net'), x.get('message'))
                        for x in v if x.get('rule') not in ('Connection Error', 'Clearance Error', 'Netlist Error')],
    }


def by_net(d):
    o = collections.defaultdict(lambda: {'lines': [], 'vias': []})
    for x in d['copper']['lines']:
        o[x.get('net')]['lines'].append(x)
    for x in d['copper']['vias']:
        o[x.get('net')]['vias'].append(x)
    return o


def main():
    bad = []
    nets = [n for c in json.load(open(MANIFEST, encoding='utf-8')) for n in c['nets']]
    keep = [n for n in nets if n not in TARGETS]
    b, a = json.load(open(BEFORE, encoding='utf-8')), json.load(open(AFTER, encoding='utf-8'))
    s_pre, s_app, s_fin = drcstat(DRC_BEFORE), drcstat(DRC_CHUNKS), drcstat(DRC_FINAL)

    emit('=== DRC SUMMARY ===')
    emit('pre-149nets: total=%d signal=%d clearance=%d netlist_error=%d' % (
        s_pre['total'], s_pre['signal'], s_pre['clearance'], s_pre['netlist_error']))
    emit('149 applied:  total=%d signal=%d clearance=%d netlist_error=%d' % (
        s_app['total'], s_app['signal'], s_app['clearance'], s_app['netlist_error']))
    emit('after cleanup:total=%d signal=%d clearance=%d netlist_error=%d passed=%r' % (
        s_fin['total'], s_fin['signal'], s_fin['clearance'], s_fin['netlist_error'], s_fin['passed']))
    emit('counts after: ' + json.dumps(dict(s_fin['counts']), ensure_ascii=False))

    # 1) Clearance zero
    emit('CLEARANCE: %d (must be 0) %s' % (s_fin['clearance'], 'OK' if s_fin['clearance'] == 0 else 'FAIL'))
    if s_fin['clearance'] != 0:
        bad.append('clearance != 0')
        for row in s_fin['clearance_rows']:
            emit('  ' + json.dumps(row, ensure_ascii=False))

    # 2) unconnected: 98 + newly broken points of the 3 target nets
    base = s_app['signal']
    new_per_net = {n: s_fin['sig_nets'].get(n, 0) for n in TARGETS}
    expect_signal = base + sum(new_per_net.values())
    emit('SIGNAL UNCONNECTED: applied=%d + newly broken %s (=%d) = expected %d ; actual %d %s' % (
        base, json.dumps(new_per_net, ensure_ascii=False), sum(new_per_net.values()),
        expect_signal, s_fin['signal'],
        'OK' if s_fin['signal'] == expect_signal else 'FAIL'))
    if s_fin['signal'] != expect_signal:
        bad.append('signal unconnected count mismatch')
    emit('NOTE new broken points are counted from DRC after reload; '
         'nets completely absent from the final DRC are not counted (checked separately below).')

    # 3) fixed objects
    emit('=== FIXED OBJECTS (before backup vs after reload) ===')
    for k in ['components', 'outline', 'silk', 'rules']:
        ok = h(b[k]) == h(a[k])
        emit('%s %d/%s vs %d/%s %s' % (k, len(b[k]), h(b[k]), len(a[k]), h(a[k]), 'MATCH' if ok else 'DIFF'))
        if not ok:
            bad.append('fixed object %s changed' % k)
    emit('copperLayers %s vs %s' % (b['copperLayers'], a['copperLayers']))
    if b['copperLayers'] != a['copperLayers']:
        bad.append('copperLayers changed')

    # 4) residual connection errors on the other 146 targets
    resid = {n: c for n, c in s_fin['sig_nets'].items() if n in keep}
    emit('=== OTHER 146 NETS residual connection errors: %d %s' % (len(resid), json.dumps(resid, ensure_ascii=False)))
    if resid:
        bad.append('residual connection errors on kept nets')

    # 5) copper of kept nets unchanged after real reload
    cb, ca = by_net(b), by_net(a)
    diffs = [n for n in keep if h(cb.get(n, {'lines': [], 'vias': []})) != h(ca.get(n, {'lines': [], 'vias': []}))]
    emit('=== COPPER after reload: lines %d->%d vias %d->%d ; kept-net hash mismatches=%d' % (
        len(b['copper']['lines']), len(a['copper']['lines']),
        len(b['copper']['vias']), len(a['copper']['vias']), len(diffs)))
    if diffs:
        bad.append('kept-net copper hash changed: ' + json.dumps(diffs, ensure_ascii=False)[:200])
    for t in TARGETS:
        x = ca.get(t, {'lines': [], 'vias': []})
        emit('removed net %r: lines=%d vias=%d %s' % (t, len(x['lines']), len(x['vias']), 'OK' if not x['lines'] and not x['vias'] else 'FAIL'))
        if x['lines'] or x['vias']:
            bad.append('removed net still has copper: %s' % t)
    extra = set(ca) - set(nets)
    emit('nets with copper after reload=%d extra=%r' % (len(ca), sorted(extra)))
    if extra:
        bad.append('extra nets with copper')

    # 6) baseline Netlist Error unchanged
    emit('NETLIST ERROR: pre=%d applied=%d final=%d %s' % (
        s_pre['netlist_error'], s_app['netlist_error'], s_fin['netlist_error'],
        'OK' if s_fin['netlist_error'] == s_pre['netlist_error'] else 'FAIL'))
    if s_fin['netlist_error'] != s_pre['netlist_error']:
        bad.append('netlist error count changed')
    emit('OTHER RULES after: ' + json.dumps(s_fin['other_rules'], ensure_ascii=False))

    emit('FINAL VERDICT: ' + ('PASS' if not bad else 'FAIL ' + json.dumps(bad, ensure_ascii=False)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
