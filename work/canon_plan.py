#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Canonicalise a routing plan so the editor's length check can pass.

`pcb plan-apply` verifies each net's total track length against the plan and
aborts the whole chunk when they differ ("board does not match the plan ...
first: net X length").  The editor merges copper that lies on itself, while the
plan keeps every segment the router emitted -- including the backtracking spurs
a pad escape leaves behind (B05A-1 POOL1_OUT_ADDR4: 3310->3580 then 3580->3320,
260 mil of duplicate copper).  Sum(plan) is therefore larger than the copper
the editor can build, and the chunk fails on an otherwise correct plan.

This rewrites every net/layer as the *union* of its segments, so sum == union
and the plan is exactly the copper that will exist after the write.  Nothing
about connectivity changes: the union covers the same geometry.

usage: canon_plan.py <plan_in> <plan_out> [--dump <dump for pad keep-outs>]
"""
import json, sys
from shapely.geometry import LineString
from shapely.ops import unary_union


def r2(v):
    return round(float(v), 2)


def canon(entry):
    out, removed = [], 0
    per_layer = {}
    for s in entry.get('lines') or []:
        per_layer.setdefault(s['Layer'], []).append(s)
    for layer, segs in sorted(per_layer.items()):
        lines = [LineString([(s['X1'], s['Y1']), (s['X2'], s['Y2'])]) for s in segs]
        sum_len = sum(g.length for g in lines)
        u = unary_union(lines)
        parts = list(u.geoms) if hasattr(u, 'geoms') else [u]
        union_len = u.length
        for g in parts:
            cs = list(g.coords)
            for a, b in zip(cs, cs[1:]):
                if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
                    continue
                out.append({'Layer': layer, 'X1': r2(a[0]), 'Y1': r2(a[1]),
                            'X2': r2(b[0]), 'Y2': r2(b[1])})
        # report how much duplicate copper this layer carried
        if sum_len - union_len > 0.5:
            removed += sum_len - union_len
    e = dict(entry)
    e['lines'] = out
    return e, removed


def main():
    pin, pout = sys.argv[1], sys.argv[2]
    plan = json.load(open(pin, encoding='utf-8'))
    tot_before = sum(len(e.get('lines') or []) for e in plan)
    tot_after, dup = 0, 0.0
    out = []
    for e in plan:
        if not e.get('lines'):
            out.append(e)
            continue
        e2, rem = canon(e)
        if rem:
            print('  %-32s duplicate copper %.1f mil removed (%.0f -> %.0f segs)'
                  % (e['net'], rem, len(e['lines']), len(e2['lines'])))
        dup += rem
        tot_after += len(e2['lines'])
        out.append(e2)
    json.dump(out, open(pout, 'w', encoding='utf-8'), ensure_ascii=False)
    print('segments %d -> %d, duplicate copper removed %.1f mil'
          % (tot_before, tot_after, dup))
    return 0


if __name__ == '__main__':
    sys.exit(main())
