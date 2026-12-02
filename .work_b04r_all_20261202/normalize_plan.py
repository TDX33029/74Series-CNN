#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Normalize a routing plan so it matches what EasyEDA stores.

- drop exact duplicate / reversed segments
- merge same-layer collinear overlapping or touching segments into their union
  (EasyEDA merges them anyway, so the raw plan length never matches)

Both operations preserve the copper area and the net's connectivity.
"""
import json, sys, os
from collections import defaultdict


def canon(s):
    x1, y1, x2, y2 = s['X1'], s['Y1'], s['X2'], s['Y2']
    # order endpoints deterministically (by x then y) so reversed dupes collapse
    if (x2, y2) < (x1, y1):
        x1, y1, x2, y2 = x2, y2, x1, y1
    return s['Layer'], x1, y1, x2, y2


def line_key(x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if abs(dy) < 1e-9:
        return ('H', round(y1, 4)), 'x'
    if abs(dx) < 1e-9:
        return ('V', round(x1, 4)), 'y'
    if abs(dx - dy) < 1e-9:
        return ('D+', round(y1 - x1, 4)), 'x'
    if abs(dx + dy) < 1e-9:
        return ('D-', round(y1 + x1, 4)), 'x'
    return None, None


def normalize_entry(e):
    segs = []
    seen = set()
    for s in e.get('lines', []):
        k = canon(s)
        if k in seen:
            continue
        seen.add(k)
        segs.append(k)
    groups = defaultdict(list)
    for (L, x1, y1, x2, y2) in segs:
        (kind, c), axis = line_key(x1, y1, x2, y2)
        if kind is None:
            groups[('RAW', L, round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4))].append(None)
            continue
        t1 = x1 if axis == 'x' else y1
        t2 = x2 if axis == 'x' else y2
        groups[(L, kind, c)].append((min(t1, t2), max(t1, t2)))
    out = []
    for key, intervals in groups.items():
        if key[0] == 'RAW':
            L, x1, y1, x2, y2 = key[1:]
            out.append(dict(Layer=L, X1=x1, Y1=y1, X2=x2, Y2=y2))
            continue
        L, kind, c = key
        intervals.sort()
        merged = []
        for a, b in intervals:
            if merged and a <= merged[-1][1] + 1e-6:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            if b - a < 1e-6:
                continue
            if kind == 'H':
                out.append(dict(Layer=L, X1=a, Y1=c, X2=b, Y2=c))
            elif kind == 'V':
                out.append(dict(Layer=L, X1=c, Y1=a, X2=c, Y2=b))
            elif kind == 'D+':   # y = x + c
                out.append(dict(Layer=L, X1=a, Y1=a + c, X2=b, Y2=b + c))
            else:                # y = -x + c
                out.append(dict(Layer=L, X1=a, Y1=-a + c, X2=b, Y2=-b + c))
    e2 = dict(e)
    e2['lines'] = out
    return e2


def main():
    src, dst = sys.argv[1], sys.argv[2]
    p = json.load(open(src, encoding='utf-8'))
    q = [normalize_entry(e) for e in p]
    json.dump(q, open(dst, 'w', encoding='utf-8'), ensure_ascii=False)
    n0 = sum(len(e.get('lines', [])) for e in p)
    n1 = sum(len(e.get('lines', [])) for e in q)
    print(f'{src} -> {dst}: segments {n0} -> {n1}')


if __name__ == '__main__':
    main()
