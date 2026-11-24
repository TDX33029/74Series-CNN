#!/usr/bin/env python3
"""Independent final verification of B08-4_FC1 cleanup (post save+reload)."""
import collections
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(ROOT, '_before.json')          # pre-application baseline (for fixed objects)
BC = os.path.join(ROOT, '_before_cleanup.json')      # backup just before rip-up
AC = os.path.join(ROOT, '_after_cleanup.json')       # fresh dump after save+reload
DRC_BEFORE = os.path.join(ROOT, '_final_chunks_drc.json')   # terminal DRC before cleanup
DRC_AFTER = os.path.join(ROOT, '_final_cleanup_drc.json')   # DRC after cleanup
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-4_FC1\chunks\manifest.json'
TARGET = '/B08_S09_FC1/FC_MAC_EN'
EXCLUDE = {'GND', '+5V', '+VLED'}

_lines = []
def out(s):
    _lines.append(str(s))
    print(s, flush=True)

def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]

def per_net(d, net):
    ls = [x for x in d['copper']['lines'] if x.get('net') == net]
    vs = [x for x in d['copper']['vias'] if x.get('net') == net]
    return len(ls), len(vs), h(ls), h(vs)

def stat_drc(path):
    d = json.load(open(path, encoding='utf-8'))
    v = d['violations']
    counts = collections.Counter(x.get('rule') for x in v)
    sig = [x for x in v if x.get('rule') == 'Connection Error' and x.get('net', '').split('/')[-1] not in EXCLUDE]
    sig_nets = collections.Counter(x.get('net') for x in sig)
    clr = [x for x in v if x.get('rule') == 'Clearance Error']
    return {
        'total': d['total'], 'passed': d['passed'], 'counts': dict(counts),
        'signal': len(sig), 'signal_nets': dict(sig_nets), 'signal_count': len(sig_nets),
        'power': sum(1 for x in v if x.get('rule') == 'Connection Error' and x.get('net', '').split('/')[-1] in EXCLUDE),
        'clearance': len(clr),
        'clearance_details': [(x.get('net'), x.get('objType'), x.get('x'), x.get('y'), x.get('message')) for x in clr],
    }

def main():
    bc = json.load(open(BC, encoding='utf-8'))
    ac = json.load(open(AC, encoding='utf-8'))
    b0 = json.load(open(BEFORE, encoding='utf-8'))
    m = json.load(open(MANIFEST, encoding='utf-8'))
    nets = [n for c in m for n in c['nets']]
    other = [n for n in nets if n != TARGET]

    out('=== COPPER (post save+reload) ===')
    out('before_cleanup: lines=%d vias=%d' % (len(bc['copper']['lines']), len(bc['copper']['vias'])))
    out('after_cleanup : lines=%d vias=%d' % (len(ac['copper']['lines']), len(ac['copper']['vias'])))
    out('target copper after: %s' % (per_net(ac, TARGET),))
    assert per_net(ac, TARGET)[:2] == (0, 0), 'target net still has copper!'
    bad = []
    for n in other:
        if per_net(bc, n) != per_net(ac, n):
            bad.append((n, per_net(bc, n), per_net(ac, n)))
    out('other 175 nets changed after save+reload: %d %s' % (len(bad), bad[:10]))
    assert not bad, 'other nets changed after save+reload'

    out('=== FIXED OBJECTS (before-application baseline vs after cleanup) ===')
    for k in ['components', 'outline', 'silk', 'rules']:
        ok = h(b0[k]) == h(ac[k]) and len(b0[k]) == len(ac[k])
        out('%s before=%d/%s after=%d/%s %s' % (k, len(b0[k]), h(b0[k]), len(ac[k]), h(ac[k]), 'MATCH' if ok else 'DIFF'))
        assert ok, 'fixed object %s changed' % k
    out('copperLayers before=%s after=%s' % (b0['copperLayers'], ac['copperLayers']))

    out('=== DRC ===')
    s0 = stat_drc(DRC_BEFORE)
    s1 = stat_drc(DRC_AFTER)
    out('before total=%d passed=%s counts=%s' % (s0['total'], s0['passed'], s0['counts']))
    out('after  total=%d passed=%s counts=%s' % (s1['total'], s1['passed'], s1['counts']))
    out('signal unconnected before=%d after=%d (delta=%+d)' % (s0['signal'], s1['signal'], s1['signal'] - s0['signal']))
    out('signal nets before=%d after=%d' % (s0['signal_count'], s1['signal_count']))
    out('power before=%d after=%d' % (s0['power'], s1['power']))
    out('clearance before=%d after=%d' % (s0['clearance'], s1['clearance']))
    out('before clearance details:')
    for d in s0['clearance_details']:
        out('  ' + json.dumps(d, ensure_ascii=False))
    out('after clearance details:')
    for d in s1['clearance_details']:
        out('  ' + json.dumps(d, ensure_ascii=False))
    assert s1['clearance'] == 0, 'Clearance not zero!'
    # Every newly added signal-unconnected point must belong ONLY to the ripped-up net.
    delta_nets = {n: s1['signal_nets'].get(n, 0) - s0['signal_nets'].get(n, 0)
                  for n in set(s0['signal_nets']) | set(s1['signal_nets'])}
    unexpected = {n: d for n, d in delta_nets.items() if d and n != TARGET}
    out('delta by net: %s' % {n: d for n, d in delta_nets.items() if d})
    assert not unexpected, 'unexpected new break points on other nets: %s' % unexpected
    new_breaks = s1['signal_nets'].get(TARGET, 0) - s0['signal_nets'].get(TARGET, 0)
    out('new break points on target net: %d' % new_breaks)
    out('expected final signal unconnected = 62 + %d = %d (actual %d)' % (new_breaks, s0['signal'] + new_breaks, s1['signal']))
    assert new_breaks > 0 and s1['signal'] == s0['signal'] + new_breaks
    # Confirm all new target-net break points are native orphan teardrops (expected residue of rip-up).
    tgt_rows = [x for x in json.load(open(DRC_AFTER, encoding='utf-8'))['violations']
                if x.get('net') == TARGET and x.get('rule') == 'Connection Error']
    objs = collections.Counter(x.get('objType') for x in tgt_rows)
    out('target net break point objTypes: %s' % dict(objs))

    out('=== TARGET NETS RESIDUAL ===')
    target_set = set(nets)
    resid = {n: c for n, c in s1['signal_nets'].items() if n in target_set}
    out('target nets with residual connection errors=%s' % json.dumps(resid, ensure_ascii=False))
    other_resid = {n: c for n, c in resid.items() if n != TARGET}
    assert not other_resid, 'other 175 target nets have residual: %s' % other_resid
    out('other 175 target nets residual = 0 (PASS)')
    out('=== REMAINING SIGNAL UNCONNECTED NETS (%d) ===' % s1['signal_count'])
    for n, c in sorted(s1['signal_nets'].items(), key=lambda x: -x[1]):
        out('  %s %d' % (n, c))
    out('=== ALL CHECKS PASS ===')

if __name__ == '__main__':
    rc = 1
    try:
        main()
        rc = 0
    except Exception as e:
        import traceback
        out('EXCEPTION: %s' % e)
        out(traceback.format_exc())
    finally:
        with open(os.path.join(ROOT, '_verify_cleanup.log'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(_lines) + '\n')
    sys.exit(rc)
