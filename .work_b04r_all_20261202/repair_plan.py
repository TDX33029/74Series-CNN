#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local geometric repair of clearance violations in a routing plan.

Strategy: nudge one of the two offending objects by one grid step (10 mil)
perpendicular to its direction, growing/shrinking the neighbouring 45-degree
segments so every piece stays H/V/45 and connectivity is preserved.

usage: repair_plan.py <dump> <plan> <out> [--rounds 6]
"""
import json, math, os, subprocess, sys, argparse
from collections import defaultdict

EPS = 1e-6


def seg_pts(s):
    return (s['X1'], s['Y1']), (s['X2'], s['Y2'])


def direction(s):
    (x1, y1), (x2, y2) = seg_pts(s)
    dx, dy = x2 - x1, y2 - y1
    if abs(dy) < EPS:
        return 'H'
    if abs(dx) < EPS:
        return 'V'
    if abs(abs(dx) - abs(dy)) < EPS:
        return 'D'
    return 'X'


def move_segment(entries, net, si, shift):
    """Shift one H/V segment sideways by +/-d and reconnect both ends with
    45-degree jogs (neighbour geometry is left untouched)."""
    e = entries[net]
    seg = e['lines'][si]
    kind = direction(seg)
    (x1, y1), (x2, y2) = seg_pts(seg)
    if kind == 'H':
        d = shift[1]
        if abs(d) < EPS:
            return False
        sgn = 1.0 if x2 >= x1 else -1.0
        A1 = (x1 + sgn * abs(d), y1 + d)
        B1 = (x2 - sgn * abs(d), y2 + d)
        if abs(B1[0] - A1[0]) < 2 * abs(d) - EPS:
            return False
        e['lines'][si:si + 1] = [
            dict(seg, X1=x1, Y1=y1, X2=A1[0], Y2=A1[1]),
            dict(seg, Layer=seg['Layer'], X1=A1[0], Y1=A1[1], X2=B1[0], Y2=B1[1]),
            dict(seg, X1=B1[0], Y1=B1[1], X2=x2, Y2=y2),
        ]
        return True
    if kind == 'V':
        d = shift[0]
        if abs(d) < EPS:
            return False
        sgn = 1.0 if y2 >= y1 else -1.0
        A1 = (x1 + d, y1 + sgn * abs(d))
        B1 = (x2 + d, y2 - sgn * abs(d))
        if abs(B1[1] - A1[1]) < 2 * abs(d) - EPS:
            return False
        e['lines'][si:si + 1] = [
            dict(seg, X1=x1, Y1=y1, X2=A1[0], Y2=A1[1]),
            dict(seg, Layer=seg['Layer'], X1=A1[0], Y1=A1[1], X2=B1[0], Y2=B1[1]),
            dict(seg, X1=B1[0], Y1=B1[1], X2=x2, Y2=y2),
        ]
        return True
    return False


def verify(dump, plan_path):
    out = plan_path + '.verify.json'
    r = subprocess.run([sys.executable, '.work_b04r_route_20261202/scripts/verify_plan.py',
                        '--dump', dump, '--plan', plan_path, '--out', out],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    d = json.load(open(out, encoding='utf-8'))
    return d['errors'], d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dump')
    ap.add_argument('plan')
    ap.add_argument('out')
    ap.add_argument('--rounds', type=int, default=8)
    args = ap.parse_args()

    entries = {e['net']: e for e in json.load(open(args.plan, encoding='utf-8'))}
    cur = args.plan
    for rnd in range(args.rounds):
        errors, v = verify(args.dump, cur)
        if not errors:
            print('clean after', rnd, 'rounds')
            break
        print('round', rnd, 'errors', len(errors), errors[:4], flush=True)
        # pick first track-track / via-track error and try nudges
        fixed = False
        for err in errors:
            if 'track-track clearance' not in err and 'via-track clearance' not in err:
                continue
            head = err.split(':')[0]
            if '//B04_' in head:
                a, c = head.split('//B04_', 1)
                nets = [a, '/B04_' + c]
            else:
                nets = [head]
            # find the offending pair precisely
            best = None
            for i, na in enumerate(nets[:2]):
                for j, nb in enumerate(nets[:2]):
                    if i == j:
                        continue
                    A = entries[na]['lines']
                    B = entries[nb]['lines']
                    for ia, sa in enumerate(A):
                        for ib, sb in enumerate(B):
                            if sa['Layer'] != sb['Layer']:
                                continue
                            from shapely.geometry import LineString
                            la = LineString(seg_pts(sa)); lb = LineString(seg_pts(sb))
                            dist = la.distance(lb) - 6.0
                            if dist < 4.02:
                                cand = (dist, na, ia, nb, ib, sa, sb)
                                if best is None or cand[0] < best[0]:
                                    best = cand
            if best is None:
                continue
            dist, na, ia, nb, ib, sa, sb = best
            ka = direction(sa)
            if ka == 'X':
                continue
            # shift the shorter of the two
            la = math.hypot(sa['X2'] - sa['X1'], sa['Y2'] - sa['Y1'])
            lb = math.hypot(sb['X2'] - sb['X1'], sb['Y2'] - sb['Y1'])
            tgt, si, other = (na, ia, sb) if la <= lb else (nb, ib, sa)
            seg = entries[tgt]['lines'][si]
            k = direction(seg)
            try:
                if k == 'H':
                    # direction away from the other copper
                    oy = (other['Y1'] + other['Y2']) / 2.0
                    sy = (seg['Y1'] + seg['Y2']) / 2.0
                    d = 10.0 if sy <= oy else -10.0
                    ok = move_segment(entries, tgt, si, (0, d))
                else:
                    ox = (other['X1'] + other['X2']) / 2.0
                    sx = (seg['X1'] + seg['X2']) / 2.0
                    d = 10.0 if sx <= ox else -10.0
                    ok = move_segment(entries, tgt, si, (d, 0))
            except Exception as ex:
                print('  move failed', ex)
                continue
            if not ok:
                continue
            # write candidate and verify
            cand_path = args.out + f'.r{rnd}.json'
            json.dump(list(entries.values()), open(cand_path, 'w', encoding='utf-8'),
                      ensure_ascii=False)
            e2, _ = verify(args.dump, cand_path)
            if len(e2) < len(errors):
                cur = cand_path
                print('  moved', tgt, si, '->', e2 and len(e2) or 0, 'errors')
                fixed = True
                break
            else:
                # revert
                entries = {e['net']: e for e in json.load(open(cur, encoding='utf-8'))}
        if not fixed:
            print('  no improving move found')
            break
    d = json.load(open(cur, encoding='utf-8'))
    json.dump(d, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False)
    errs, _ = verify(args.dump, args.out)
    print('final errors', len(errs))
    print('\n'.join(errs[:10]))


if __name__ == '__main__':
    main()
