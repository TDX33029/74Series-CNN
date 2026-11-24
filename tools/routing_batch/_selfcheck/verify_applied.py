#!/usr/bin/env python3
"""Independent offline verification of one applied board's raw evidence.

Usage:
  python -I tools/routing_batch/_selfcheck/verify_applied.py <applied_dir> [--applied-nets n1,n2,...]

Checks, without touching EDA:
  - raw DRC: signal unconnected counts before/after (excluding GND/+5V/+VLED)
  - Clearance-like violations before/after must be 0 (or unchanged, reported)
  - applied nets fully cleared at final
  - fixed objects (components/outline/silk) SHA-256 identical before/after
Prints PASS/FAIL summary.
"""
import hashlib
import json
import os
import sys
from collections import Counter

PWR = {'GND', '+5V', '+VLED'}


def load(base, name):
    return json.load(open(os.path.join(base, name), encoding='utf-8'))


def sig(vs):
    return Counter(v.get('net') for v in vs if v.get('net') not in PWR)


def canon(o):
    return hashlib.sha256(
        json.dumps(o, sort_keys=True, ensure_ascii=False).encode('utf-8')
    ).hexdigest()[:16]


def main():
    base = sys.argv[1]
    applied = set()
    if '--applied-nets' in sys.argv:
        applied = set(sys.argv[sys.argv.index('--applied-nets') + 1].split(','))

    b = load(base, '_before_drc.json')
    a = load(base, '_final_drc.json')
    ok = True

    for tag, d in (('before', b), ('final', a)):
        cl = [v for v in d['violations']
              if 'clearance' in (v.get('rule') or '').lower()]
        print('%s: total=%d counts=%s clearance_like=%d' %
              (tag, d['total'], d['counts'], len(cl)))
        if cl:
            ok = False

    bs, as_ = sig(b['violations']), sig(a['violations'])
    sb, sa = sum(bs.values()), sum(as_.values())
    print('signal unconn: %d -> %d (delta %+d)' % (sb, sa, sa - sb))
    print('remaining signal nets:', dict(as_))
    unresolved = sorted(n for n in applied if as_.get(n, 0))
    if unresolved:
        ok = False
        print('APPLIED NETS STILL UNCONNECTED:', unresolved)
    else:
        print('applied nets cleared at final:', 'YES' if applied else 'n/a')

    bo, ao = load(base, '_before.json'), load(base, '_after.json')
    for k in ('components', 'outline', 'silk'):
        x, y = canon(bo.get(k)), canon(ao.get(k))
        same = x == y
        print('fixed %-11s %d -> %d hash %s %s %s' %
              (k, len(bo.get(k) or []), len(ao.get(k) or []), x, y,
               'MATCH' if same else 'DIFF'))
        if not same:
            ok = False

    print('RESULT:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
