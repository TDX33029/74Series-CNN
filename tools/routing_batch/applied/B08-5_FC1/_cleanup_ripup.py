#!/usr/bin/env python3
"""Guarded cleanup rip-up for B08-5_FC1 only.

Verifies the three target nets are unique/exact in a FRESH dump and in the
149-net manifest before calling `easyeda pcb rip-up` with a subprocess argv
list (no shell, so `$`, `/` and Git Bash path mangling never apply).

Usage:
  python -I _cleanup_ripup.py --window <W> --project <P> --doc <DOC>
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
HERE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-5_FC1')
MANIFEST = os.path.join(ROOT, 'tools', 'routing_batch', 'plans',
                        'B08-5_FC1', 'chunks', 'manifest.json')
# Python string literals: '$' etc. are passed as argv, never via a shell.
TARGETS = ['$2N2392', '/B08_S09_FC1/FC_POINT_LAST', 'FC1_REQ_START']
FRESH = os.path.join(HERE, '_before_cleanup.json')  # just-written backup snapshot


def emit(s):
    sys.stdout.buffer.write((s + '\n').encode('utf-8', 'replace'))
    sys.stdout.flush()


def main():
    a = sys.argv[1:]
    def take(flag, default=None):
        if flag in a:
            i = a.index(flag)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return default
    window = take('--window')
    project = take('--project', '74CNN-BRD')
    doc = take('--doc')
    common = ['--window', window, '--project', project, '--doc', doc]
    if not window or not doc:
        raise SystemExit('window/doc required')

    # Guard 1: manifest has exactly 149 unique nets, all three targets present once.
    mani = json.load(open(MANIFEST, encoding='utf-8'))
    nets = [n for c in mani for n in c['nets']]
    assert len(nets) == 149 and len(set(nets)) == 149, 'manifest net set unexpected'
    for t in TARGETS:
        assert nets.count(t) == 1, 'manifest target count != 1: %r' % t
    emit('MANIFEST_GUARD OK 149 unique nets; 3 targets occur once each')

    # Guard 2: the FRESH backup dump must contain exactly the expected nets,
    # no near-name collisions, and non-zero copper for all three targets.
    d = json.load(open(FRESH, encoding='utf-8'))
    cap = json.load(open(FRESH + '.capture.json', encoding='utf-8'))['capture']
    assert cap['windowId'] == window and cap['documentUuid'] == doc, 'fresh dump identity mismatch'
    assert cap['identityVerified'] is True, 'fresh dump identity not verified'
    cop = d['copper']['lines'] + d['copper']['vias']
    from collections import Counter
    c = Counter(x.get('net') for x in cop)
    assert set(c) == set(nets), 'fresh dump copper net set != manifest net set'
    for t in TARGETS:
        assert c[t] > 0, 'fresh dump has no copper for %r' % t
        # no other net whose name contains or is contained by target
        others = [n for n in c if n != t and (t in n or n in t)]
        assert not others, 'near-name collision for %r: %r' % (t, others)
        emit('DUMP_GUARD OK %r copper=%d (lines=%d vias=%d)' % (
            t, c[t], sum(1 for x in d['copper']['lines'] if x.get('net') == t),
            sum(1 for x in d['copper']['vias'] if x.get('net') == t)))

    # Execute: argv list, one --net per target, no shell anywhere.
    cmd = ['easyeda', 'pcb', 'rip-up']
    for t in TARGETS:
        cmd += ['--net', t]
    cmd += common
    emit('RUN argv: ' + json.dumps(cmd, ensure_ascii=False))
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=600)
    rec = {'argv': cmd, 'exit': p.returncode, 'stdout': p.stdout or '', 'stderr': p.stderr or ''}
    with open(os.path.join(HERE, '_cleanup_ripup_result.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    emit('exit=%d' % p.returncode)
    emit('stdout: ' + (p.stdout or '')[:2500])
    emit('stderr: ' + (p.stderr or '')[:1500])
    try:
        j = json.loads(p.stdout or '')
        emit('result ok=%r nets=%r' % (j.get('ok'), j.get('nets')))
    except Exception:
        pass
    sys.exit(p.returncode)


if __name__ == '__main__':
    main()
