#!/usr/bin/env python3
"""Independent verification of the B06-4_CONV2 single-net cleanup.

Compares copper per-net lines/vias hashes, fixed-object hashes and DRC results.

Usage: python -I _verify_cleanup.py <before.json> <after.json> [prev_drc.json] [final_drc.json]
"""
import hashlib
import json
import sys
from collections import defaultdict

TARGET = '/B06_S08_CONV2/C2_ADD_SEL1'
POWER_NETS = {'GND', '+5V', '+VLED'}
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B06-4_CONV2\chunks\manifest.json'


def load(p):
    return json.load(open(p, encoding='utf-8'))


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def fixed_hash(o):
    return hashlib.sha256(canon(o).encode('utf-8')).hexdigest()


def net_hash(items):
    return hashlib.sha256('\n'.join(sorted(canon(x) for x in items)).encode('utf-8')).hexdigest()


def copper_index(d):
    cu = d['copper']
    lines, vias = defaultdict(list), defaultdict(list)
    for x in cu['lines']:
        lines[x.get('net', '')].append(x)
    for x in cu['vias']:
        vias[x.get('net', '')].append(x)
    return lines, vias, cu


def main():
    before, after = load(sys.argv[1]), load(sys.argv[2])
    ok = True
    bl, bv, bcu = copper_index(before)
    al, av, acu = copper_index(after)

    print('=== COPPER TOTALS ===')
    print('before: lines=%d vias=%d arcs=%d' % (len(bcu['lines']), len(bcu['vias']), len(bcu.get('arcs', []))))
    print('after : lines=%d vias=%d arcs=%d' % (len(acu['lines']), len(acu['vias']), len(acu.get('arcs', []))))
    print('delta : lines=%+d vias=%+d' % (len(acu['lines']) - len(bcu['lines']), len(acu['vias']) - len(bcu['vias'])))

    print('=== TARGET NET COPPER ===')
    for label, lines, vias in [('before', bl, bv), ('after', al, av)]:
        print('%s: lines=%d vias=%d' % (label, len(lines.get(TARGET, [])), len(vias.get(TARGET, []))))
    good = (len(al.get(TARGET, [])), len(av.get(TARGET, []))) == (0, 0)
    ok &= good
    print('target copper zero:', 'PASS' if good else 'FAIL')

    # 131 NETS FROM MANIFEST: all except the rip net must be byte-for-byte hash identical
    manifest = load(MANIFEST)
    target_nets = [n for c in manifest for n in c['nets']]
    assert len(target_nets) == 131 and len(set(target_nets)) == 131
    other_nets = [n for n in target_nets if n != TARGET]
    print('=== OTHER 130 TARGET NETS: per-net hash+count ===')
    mism = []
    for n in other_nets:
        binfo = (len(bl.get(n, [])), len(bv.get(n, [])),
                 net_hash(bl.get(n, [])), net_hash(bv.get(n, [])))
        ainfo = (len(al.get(n, [])), len(av.get(n, [])),
                 net_hash(al.get(n, [])), net_hash(av.get(n, [])))
        if binfo != ainfo:
            mism.append((n, binfo, ainfo))
    print('other net count=%d mismatched=%d' % (len(other_nets), len(mism)))
    for n, b, a in mism[:20]:
        print('  MISMATCH', n, b, a)
    ok &= not mism

    # all remaining nets (including non-manifest and netless) must be unchanged
    all_other = sorted((set(bl) | set(al)) - {TARGET})
    all_mism = []
    for n in all_other:
        binfo = (len(bl.get(n, [])), len(bv.get(n, [])),
                 net_hash(bl.get(n, [])), net_hash(bv.get(n, [])))
        ainfo = (len(al.get(n, [])), len(av.get(n, [])),
                 net_hash(al.get(n, [])), net_hash(av.get(n, [])))
        if binfo != ainfo:
            all_mism.append(n)
    print('all non-target nets count=%d mismatched=%d' % (len(all_other), len(all_mism)))
    if all_mism:
        print('  mismatched net names:', all_mism[:30])
    ok &= not all_mism

    print('=== FIXED OBJECTS ===')
    for key in ('components', 'outline', 'silk', 'rules'):
        bh, ah = fixed_hash(before.get(key)), fixed_hash(after.get(key))
        nb = len(before.get(key, [])) if isinstance(before.get(key), list) else 'n/a'
        na = len(after.get(key, [])) if isinstance(after.get(key), list) else 'n/a'
        same = bh == ah
        ok &= same
        print('%s count %s->%s %s %s %s' % (key, nb, na, bh[:16], ah[:16], 'MATCH' if same else 'MISMATCH'))
    same = before.get('copperLayers') == after.get('copperLayers')
    ok &= same
    print('copperLayers %s->%s %s' % (before.get('copperLayers'), after.get('copperLayers'),
                                     'MATCH' if same else 'MISMATCH'))

    print('=== DRC (if provided) ===')
    if len(sys.argv) > 4:
        prev, final = load(sys.argv[3]), load(sys.argv[4])

        def stats(d):
            v = d['violations']
            ce = [x for x in v if x.get('rule') == 'Connection Error']
            sig = [x for x in ce if x.get('net') not in POWER_NETS]
            return {
                'total': d['total'], 'counts': d['counts'],
                'clearance': sum(1 for x in v if x.get('rule') == 'Clearance Error'),
                'signal_unconn': len(sig), 'signal_nets': len(set(x['net'] for x in sig)),
                'all_ce': len(ce), 'target_ce': sum(1 for x in ce if x.get('net') == TARGET),
            }

        ps, fs = stats(prev), stats(final)
        print('prev :', json.dumps(ps, ensure_ascii=False, sort_keys=True))
        print('final:', json.dumps(fs, ensure_ascii=False, sort_keys=True))
        print('clearance zero:', fs['clearance'] == 0)
        print('signal unconn delta:', fs['signal_unconn'] - ps['signal_unconn'])
        ok &= fs['clearance'] == 0
        # DRC changed nets: only TARGET may gain violations
        def per_net(d):
            c = defaultdict(int)
            for x in d['violations']:
                c[x.get('net', '')] += 1
            return c
        pcn, fcn = per_net(prev), per_net(final)
        changed = sorted(set(pcn) | set(fcn))
        changed = [n for n in changed if pcn[n] != fcn[n]]
        print('DRC changed nets:', changed)
        ok &= all(n == TARGET for n in changed)
        # 130 other target nets must have zero residual Connection Errors
        residual = {n: fcn[n] for n in other_nets if fcn[n] > 0}
        print('other 130 target nets with residual violations:', len(residual))
        if residual:
            print('  ', dict(list(residual.items())[:20]))
        ok &= not residual

    print('=== RESULT ===', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
