#!/usr/bin/env python3
"""Merge plan copper into a board dump (pure offline, for validation only).

Produces a dump whose copper contains the original copper plus the plan's
tracks/vias, so validate_plan.py can check a later pass against earlier pass
copper exactly like against the real applied copper.

Usage:
  python -I tools/routing_batch/_b092/augment_dump.py <board.json> <plan.json> <out.json>
"""
import json
import sys

LAYERS = [1, 2, 15, 16, 17, 18]


def main():
    board, planf, out = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(board, encoding='utf-8'))
    plan = json.load(open(planf, encoding='utf-8'))
    cu = dump.setdefault('copper', {})
    cu.setdefault('lines', [])
    cu.setdefault('vias', [])
    n_l = n_v = 0
    for e in plan:
        net = e['net']
        for i, ln in enumerate(e.get('lines', [])):
            cu['lines'].append({
                'startX': ln['X1'], 'startY': ln['Y1'],
                'endX': ln['X2'], 'endY': ln['Y2'],
                'layer': LAYERS[int(ln['Layer'])],
                'lineWidth': e.get('width', 10), 'net': net,
                'locked': False,
                'primitiveId': 'aug_%s_%d_%d' % (abs(hash(net)) % 10 ** 8, i, n_l)})
            n_l += 1
        for i, v in enumerate(e.get('vias', [])):
            cu['vias'].append({
                'x': v[0], 'y': v[1], 'net': net,
                'diameter': 24.02, 'holeDiameter': 12.01, 'locked': False,
                'primitiveId': 'augv_%s_%d_%d' % (abs(hash(net)) % 10 ** 8, i, n_v)})
            n_v += 1
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(dump, f, ensure_ascii=False)
    print('augmented %s + %d lines/%d vias from %s -> %s (total %d lines / %d vias)' % (
        board, n_l, n_v, planf, out, len(cu['lines']), len(cu['vias'])))


if __name__ == '__main__':
    main()
