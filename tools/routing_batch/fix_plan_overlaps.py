#!/usr/bin/env python3
"""Merge collinear overlapping track segments in a plan-apply JSON file.

Repeatedly finds same-net/same-layer collinear segments whose projected
intervals overlap, and replaces the pair by their union segment. The copper
coverage and both outer endpoints are preserved; this removes the
out-and-back folds that EasyEDA merges on write (which break plan-apply
readback reconciliation).

Usage:
  python -I tools/routing_batch/fix_plan_overlaps.py <plan.json> <out.json>
"""
import itertools
import json
import sys

EPS = 1e-6


def classify(l):
    x1, y1, x2, y2 = map(float, (l['X1'], l['Y1'], l['X2'], l['Y2']))
    dx, dy = x2 - x1, y2 - y1
    if abs(dy) < EPS:
        return ('H', round(y1, 4), (min(x1, x2), max(x1, x2)))
    if abs(dx) < EPS:
        return ('V', round(x1, 4), (min(y1, y2), max(y1, y2)))
    if abs(abs(dx) - abs(dy)) < EPS:
        m = 1 if dx * dy > 0 else -1
        key = round(y1 - x1, 4) if m == 1 else round(y1 + x1, 4)
        return ('D%d' % m, key, (min(x1, x2), max(x1, x2)))
    return ('ANY', None, None)


def union_line(kind, key, lo, hi, template):
    l = dict(template)
    if kind == 'H':
        l.update(X1=lo, Y1=key, X2=hi, Y2=key)
    elif kind == 'V':
        l.update(X1=key, Y1=lo, X2=key, Y2=hi)
    elif kind == 'D1':
        c = key
        l.update(X1=lo, Y1=lo + c, X2=hi, Y2=hi + c)
    elif kind == 'D-1':
        c = key
        l.update(X1=lo, Y1=c - lo, X2=hi, Y2=c - hi)
    else:
        raise ValueError(kind)
    return l


def fix(plan):
    merges = 0
    for entry in plan:
        lines = entry['lines']
        while True:
            found = None
            by_layer = {}
            for i, l in enumerate(lines):
                by_layer.setdefault(l['Layer'], []).append((i, classify(l)))
            for lay, segs in by_layer.items():
                for (i, a), (j, b) in itertools.combinations(segs, 2):
                    if a[0] == 'ANY' or b[0] == 'ANY' or a[0] != b[0]:
                        continue
                    if abs(a[1] - b[1]) > EPS:
                        continue
                    lo = max(a[2][0], b[2][0])
                    hi = min(a[2][1], b[2][1])
                    if hi - lo > EPS:
                        found = (i, j, lay, a[0], a[1],
                                 min(a[2][0], b[2][0]), max(a[2][1], b[2][1]))
                        break
                if found:
                    break
            if not found:
                break
            i, j, lay, kind, key, lo, hi = found
            new = union_line(kind, key, lo, hi, lines[i])
            keep = [lines[k] for k in range(len(lines)) if k not in (i, j)]
            keep.append(new)
            entry['lines'] = keep
            lines = keep
            merges += 1
    return plan, merges


def overlaps(plan):
    n = 0
    for entry in plan:
        by_layer = {}
        for l in entry['lines']:
            by_layer.setdefault(l['Layer'], []).append(classify(l))
        for segs in by_layer.values():
            for a, b in itertools.combinations(segs, 2):
                if a[0] == 'ANY' or b[0] == 'ANY' or a[0] != b[0]:
                    continue
                if abs(a[1] - b[1]) > EPS:
                    continue
                if min(a[2][1], b[2][1]) - max(a[2][0], b[2][0]) > EPS:
                    n += 1
    return n


def main():
    src, dst = sys.argv[1], sys.argv[2]
    plan = json.load(open(src, encoding='utf-8'))
    before = overlaps(plan)
    fixed, merges = fix(plan)
    after = overlaps(fixed)
    json.dump(fixed, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('overlaps %d -> %d, merges %d, nets %d, lines %d -> %d -> %s' % (
        before, after, merges, len(fixed),
        sum(len(e['lines']) for e in plan),
        sum(len(e['lines']) for e in fixed), dst))


if __name__ == '__main__':
    main()
