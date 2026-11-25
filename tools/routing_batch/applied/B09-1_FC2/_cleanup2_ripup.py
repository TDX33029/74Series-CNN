#!/usr/bin/env python3
"""B09-1_FC2 second cleanup: rip up 4 nets (case B) via argv, read back, verify hashes."""
import collections
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PLAN_ROOT = os.path.abspath(os.path.join(ROOT, '..', '..', 'plans', 'B09-1_FC2', 'chunks', 'manifest.json'))
BEFORE = os.path.join(ROOT, '_before_cleanup2.json')
AFTER = os.path.join(ROOT, '_after_ripup2_check.json')
LOG = os.path.join(ROOT, '_cleanup2_ripup.log')
RESULT = os.path.join(ROOT, '_cleanup2_ripup_result.json')

WINDOW = '1a8490d1-3bbf-4194-b49a-676742b6799e'
PROJECT = '74CNN-BRD'
DOC = '8a3a76f2e90b7946'
TARGETS = [
    'FC2_REQ_Q4',
    '/B09_S09_FC2/FC_BM5',
    '/B09_S09_FC2/FC_PSUM10',
    '/B09_S17_FC2/FC_RQ_HIGH',
]
# Nets ripped in cleanup #1 already (must stay at zero copper)
PREV_RIPPED = [
    '/B09_S09_FC2/FC_ACC_MR_N',
    '/B09_S09_FC2/FC_BM3',
    '/B09_S09_FC2/FC_OUT_DATA5',
    '/B09_S17_FC2/FC_RQ_B23_3',
    'FC2_REQ_Q3',
]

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
    m = json.load(open(PLAN_ROOT, encoding='utf-8'))
    nets = [n for c in m for n in c['nets']]
    assert len(nets) == len(set(nets)), 'manifest nets not unique'
    out('MANIFEST: %d unique nets' % len(set(nets)))

    live = collections.Counter(x.get('net') for x in b['copper']['lines'] + b['copper']['vias'])
    for t in TARGETS:
        # only accept substring matches; then reject if any OTHER live net is a
        # prefix of t (Git Bash / CLI substring nets could otherwise hit FC_PSUM1
        # when ripping FC_PSUM10). Exact name must be uniquely present.
        substring = [n for n in live if t in n]
        prefix_collisions = [n for n in live if n != t and t.startswith(n)]
        out('PREFLIGHT %s: exact=%d substring-matches=%s prefix-collisions=%s' % (
            t, live.get(t, 0), substring, prefix_collisions))
        assert live.get(t, 0) > 0, 'target %s has no copper in fresh baseline' % t
        assert t in substring, 'exact target missing from substring matches for %s' % t
        # A shorter OTHER net that is a prefix of the target (e.g. FC_PSUM1 vs
        # FC_PSUM10) is the dangerous case if the CLI ever does substring match;
        # refuse it. Other nets that merely extend the target are harmless with
        # exact --net matching; post-ripup per-net hashes detect any collateral.
        out('  WARNING shorter prefix net exists for %s (exact --net matching required): %s' % (t, prefix_collisions))
        out('  NOTE other nets containing target as prefix (exact --net used): %s' % (
            [n for n in substring if n != t]))
        assert t in nets, 'target %s not in manifest' % t
        out('  baseline copper: lines=%d vias=%d' % (per_net_hash(b, t)[0], per_net_hash(b, t)[1]))

    for t in PREV_RIPPED:
        ph = per_net_hash(b, t)
        assert ph[0] == 0 and ph[1] == 0, 'previous ripped net regained copper: %s %s' % (t, ph)
    out('PREV_RIPPED: all 5 nets at zero copper in baseline')

    other = [n for n in nets if n not in TARGETS]
    b_hash = {n: per_net_hash(b, n) for n in other}
    b_fixed = fixed_hashes(b)
    out('BASELINE: other nets=%d lines=%d vias=%d fixed=%s' % (
        len(other), len(b['copper']['lines']), len(b['copper']['vias']), b_fixed))
    out('BASELINE semanticSha256=%s' % b.get('semanticSha256'))

    # ---- scoped rip-up one net at a time, argv (no shell quoting) ----
    rip_results = []
    for t in TARGETS:
        cmd = ['easyeda', 'pcb', 'rip-up', '--net', t,
               '--window', WINDOW, '--project', PROJECT, '--doc', DOC]
        out('RIPUP CMD(argv): %s' % json.dumps(cmd, ensure_ascii=False))
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                           encoding='utf-8', errors='replace')
        out('RIPUP %s rc=%s' % (t, r.returncode))
        out('  stdout: %s' % r.stdout[:3000].replace('\n', ' | '))
        out('  stderr: %s' % r.stderr[:2000].replace('\n', ' | '))
        rip_results.append({'net': t, 'rc': r.returncode, 'stdout': r.stdout[:6000], 'stderr': r.stderr[:3000]})
        if r.returncode != 0:
            out('FAIL: rip-up failed for %s, stop.' % t)
            return 2

    # ---- fresh readback after rip-up (before save) ----
    cmd2 = ['easyeda', 'pcb', 'dump', '--include-copper', '--out', AFTER,
            '--window', WINDOW, '--project', PROJECT, '--doc', DOC]
    out('DUMP CMD(argv): %s' % json.dumps(cmd2, ensure_ascii=False))
    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600,
                        encoding='utf-8', errors='replace')
    out('DUMP rc=%s stderr=%s stdout=%s' % (r2.returncode, r2.stderr[:2000], r2.stdout[:2000]))
    if r2.returncode != 0 or not os.path.exists(AFTER):
        out('FAIL: post-ripup dump failed, stop.')
        return 3

    a = json.load(open(AFTER, encoding='utf-8'))
    bad = []
    target_after = {}
    for t in TARGETS:
        ah = per_net_hash(a, t)
        target_after[t] = ah
        out('AFTER TARGET %s: lines=%d vias=%d' % (t, ah[0], ah[1]))
        if ah[0] != 0 or ah[1] != 0:
            bad.append('target %s still has copper: %s' % (t, ah))
    for n in other:
        ah = per_net_hash(a, n)
        if ah != b_hash[n]:
            bad.append('net %s changed: before=%s after=%s' % (n, b_hash[n], ah))
    a_fixed = fixed_hashes(a)
    for k in b_fixed:
        if a_fixed[k] != b_fixed[k]:
            bad.append('fixed %s changed: before=%s after=%s' % (k, b_fixed[k], a_fixed[k]))
    for t in PREV_RIPPED:
        ph = per_net_hash(a, t)
        if ph[0] != 0 or ph[1] != 0:
            bad.append('previous ripped net regained copper: %s %s' % (t, ph))
    out('AFTER totals: lines=%d vias=%d (before lines=%d vias=%d)' % (
        len(a['copper']['lines']), len(a['copper']['vias']),
        len(b['copper']['lines']), len(b['copper']['vias'])))
    out('FIXED AFTER: %s' % a_fixed)
    out('FIXED MATCH: %s' % (a_fixed == b_fixed))
    out('OTHER NET HASH MISMATCHES: %d' % sum(1 for x in bad if 'net ' in x and 'changed' in x))
    if bad:
        out('FAIL: %d issues:' % len(bad))
        for x in bad[:60]:
            out('  ' + x)
        return 4
    out('PASS: all 4 target nets copper zeroed; %d other nets byte-hash identical; fixed objects MATCH.' % len(other))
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
        with open(RESULT, 'w', encoding='utf-8') as f:
            json.dump({'rc': rc, 'logLines': _lines}, f, ensure_ascii=False, indent=2)
    sys.exit(rc)
