#!/usr/bin/env python3
"""B08-4_FC1 cleanup: verify net name, rip up ONE net via argv, read back & compare hashes."""
import collections
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(ROOT, '_before_cleanup.json')
AFTER = os.path.join(ROOT, '_after_ripup_check.json')
LOG = os.path.join(ROOT, '_cleanup_ripup.log')

WINDOW = '0b6ca250-23d5-48bb-b36e-ab17830e6e8a'
PROJECT = '74CNN-BRD'
DOC = 'bee5fd029b4385d7'
TARGET = '/B08_S09_FC1/FC_MAC_EN'  # embedded to avoid Git Bash /-path mangling
MANIFEST = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-4_FC1\chunks\manifest.json'

_lines = []
def out(s):
    _lines.append(str(s))
    print(s, flush=True)


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def per_net_hash(d, net):
    ls = [x for x in d['copper']['lines'] if x.get('net') == net]
    vs = [x for x in d['copper']['vias'] if x.get('net') == net]
    return (len(ls), len(vs), h(ls), h(vs))


def fixed_hashes(d):
    return {k: (len(d[k]), h(d[k])) for k in ['components', 'outline', 'silk', 'rules']}


def main():
    b = json.load(open(BEFORE, encoding='utf-8'))
    m = json.load(open(MANIFEST, encoding='utf-8'))
    nets = [n for c in m for n in c['nets']]
    assert len(nets) == 176 and len(set(nets)) == 176, 'manifest net count/identity unexpected'
    assert TARGET in nets, 'TARGET not in manifest nets'

    # net-name preflight: exact full name must be present in fresh baseline
    live = collections.Counter(x.get('net') for x in b['copper']['lines'] + b['copper']['vias'])
    matches = [n for n in live if TARGET in n or n in TARGET]
    out('NET PREFLIGHT: exact-match=%s all-matches=%s' % (live.get(TARGET, 0), matches))
    assert matches == [TARGET], 'ambiguous net name, abort: %s' % matches
    assert live.get(TARGET, 0) > 0, 'target net has no copper in fresh baseline'
    out('TARGET baseline copper: lines=%d vias=%d' % (per_net_hash(b, TARGET)[0], per_net_hash(b, TARGET)[1]))

    other = [n for n in nets if n != TARGET]
    b_hash = {n: per_net_hash(b, n) for n in other}
    b_fixed = fixed_hashes(b)
    out('BASELINE: other nets=%d lines=%d vias=%d fixed=%s' % (
        len(other), len(b['copper']['lines']), len(b['copper']['vias']), b_fixed))

    # ---- scoped rip-up (argv, no shell quoting) ----
    cmd = ['easyeda', 'pcb', 'rip-up', '--net', TARGET,
           '--window', WINDOW, '--project', PROJECT, '--doc', DOC]
    out('RIPUP CMD(argv): %s' % json.dumps(cmd, ensure_ascii=False))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, encoding='utf-8', errors='replace')
    out('RIPUP rc=%s' % r.returncode)
    out('RIPUP stdout: %s' % r.stdout[:6000])
    out('RIPUP stderr: %s' % r.stderr[:6000])
    if r.returncode != 0:
        out('FAIL: rip-up command failed, stop.')
        return 2

    # ---- fresh readback after rip-up (before save) ----
    cmd2 = ['easyeda', 'pcb', 'dump', '--include-copper', '--out', AFTER,
            '--window', WINDOW, '--project', PROJECT, '--doc', DOC]
    out('DUMP CMD(argv): %s' % json.dumps(cmd2, ensure_ascii=False))
    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600, encoding='utf-8', errors='replace')
    out('DUMP rc=%s stderr=%s stdout=%s' % (r2.returncode, r2.stderr[:2000], r2.stdout[:2000]))
    if r2.returncode != 0 or not os.path.exists(AFTER):
        out('FAIL: post-ripup dump failed, stop.')
        return 3

    a = json.load(open(AFTER, encoding='utf-8'))
    t = per_net_hash(a, TARGET)
    out('AFTER TARGET copper: lines=%d vias=%d' % (t[0], t[1]))
    bad = []
    if t[0] != 0 or t[1] != 0:
        bad.append('target net still has copper: %s' % (t,))
    for n in other:
        ah = per_net_hash(a, n)
        if ah != b_hash[n]:
            bad.append('net %s changed: before=%s after=%s' % (n, b_hash[n], ah))
    a_fixed = fixed_hashes(a)
    for k in b_fixed:
        if a_fixed[k] != b_fixed[k]:
            bad.append('fixed %s changed: before=%s after=%s' % (k, b_fixed[k], a_fixed[k]))
    out('AFTER totals: lines=%d vias=%d' % (len(a['copper']['lines']), len(a['copper']['vias'])))
    out('FIXED AFTER: %s' % a_fixed)
    if bad:
        out('FAIL: %d mismatches:' % len(bad))
        for x in bad[:40]:
            out('  ' + x)
        return 4
    out('PASS: target copper zeroed; 175 other nets byte-hash identical; fixed objects MATCH.')
    return 0


if __name__ == '__main__':
    rc = 1
    try:
        rc = main()
    except Exception as e:
        import traceback
        out('EXCEPTION: %s' % e)
        out(traceback.format_exc())
    finally:
        with open(LOG, 'w', encoding='utf-8') as f:
            f.write('\n'.join(_lines) + '\n')
    sys.exit(rc)
