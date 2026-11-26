#!/usr/bin/env python3
"""Validate every candidate plan and keep the one with the most nets that
actually passes the independent strict validator (pure offline).

Usage:
  python -I tools/routing_batch/_b092/pick_best.py <board.json> <candidate...> --out <best.json>
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def validate(board, plan):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'validate_plan.py'),
                        board, plan], capture_output=True, text=True, timeout=1800)
    txt = (p.stdout or '') + (p.stderr or '')
    return ('RESULT: PASS' in txt), txt


def main():
    argv = sys.argv[1:]
    if '--out' not in argv:
        print('usage: pick_best.py <board.json> <candidate...> --out <best.json>')
        return 2
    i = argv.index('--out')
    out = argv[i + 1]
    rest = argv[:i]
    board, cands = rest[0], rest[1:]

    results = []
    for c in cands:
        if not os.path.exists(c):
            print('skip missing %s' % c, flush=True)
            continue
        try:
            plan = json.load(open(c, encoding='utf-8'))
        except Exception as e:
            print('skip unreadable %s (%s)' % (c, e), flush=True)
            continue
        if not isinstance(plan, list) or not plan:
            print('skip empty %s' % c, flush=True)
            continue
        ok, txt = validate(board, c)
        print('%-46s nets=%3d  %s' % (os.path.basename(c), len(plan),
                                      'PASS' if ok else 'FAIL'), flush=True)
        if ok:
            results.append((len(plan), sum(len(e['vias']) for e in plan), c))

    if not results:
        print('NO CANDIDATE PASSED', flush=True)
        return 1
    results.sort(key=lambda t: (-t[0], t[1]))
    best = results[0][2]
    plan = json.load(open(best, encoding='utf-8'))
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print('BEST %s (%d nets) -> %s' % (os.path.basename(best), results[0][0], out), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
