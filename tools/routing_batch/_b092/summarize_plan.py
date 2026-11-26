#!/usr/bin/env python3
"""Summarise a plan against the B09-2 baseline (pure offline).

Reports: net count, line/via totals, length, H/V/45 breakdown, layer use,
which residual nets are covered, and which are still missing.
"""
import json
import math
import sys

EPS = 1e-6
HDR = ['H', 'V', '45', 'OTHER']


def classify(seg):
    dx = seg['X2'] - seg['X1']
    dy = seg['Y2'] - seg['Y1']
    if abs(dy) < EPS:
        return 'H'
    if abs(dx) < EPS:
        return 'V'
    if abs(abs(dx) - abs(dy)) < 1e-3:
        return '45'
    return 'OTHER'


def main():
    board, planf, needsf = sys.argv[1], sys.argv[2], sys.argv[3]
    dump = json.load(open(board, encoding='utf-8'))
    plan = json.load(open(planf, encoding='utf-8'))
    needs = [n for n in json.load(open(needsf, encoding='utf-8')) if n]
    bb = dump['outline']['bbox']
    kinds = {}
    lens = 0.0
    layers = {}
    for e in plan:
        for l in e['lines']:
            k = classify(l)
            kinds[k] = kinds.get(k, 0) + 1
            lens += math.hypot(l['X2'] - l['X1'], l['Y2'] - l['Y1'])
            layers[l['Layer']] = layers.get(l['Layer'], 0) + 1
    nlines = sum(len(e['lines']) for e in plan)
    nvias = sum(len(e['vias']) for e in plan)
    out_of_bounds = 0
    for e in plan:
        for l in e['lines']:
            for x, y in ((l['X1'], l['Y1']), (l['X2'], l['Y2'])):
                if not (bb['minX'] <= x <= bb['maxX'] and bb['minY'] <= y <= bb['maxY']):
                    out_of_bounds += 1
        for v in e['vias']:
            if not (bb['minX'] <= v[0] <= bb['maxX'] and bb['minY'] <= v[1] <= bb['maxY']):
                out_of_bounds += 1
    covered = {e['net'] for e in plan}
    print('nets=%d lines=%d vias=%d length=%.0f mil out_of_bounds=%d' % (
        len(plan), nlines, nvias, lens, out_of_bounds))
    print('H/V/45: H=%d V=%d 45=%d OTHER=%d -> standard=%.1f%%' % (
        kinds.get('H', 0), kinds.get('V', 0), kinds.get('45', 0), kinds.get('OTHER', 0),
        100.0 * (kinds.get('H', 0) + kinds.get('V', 0) + kinds.get('45', 0)) / max(nlines, 1)))
    print('layers:', dict(sorted(layers.items())))
    print('needs=%d covered=%d missing=%d' % (len(needs), len([n for n in needs if n in covered]),
                                              len([n for n in needs if n not in covered])))
    miss = [n for n in needs if n not in covered]
    if miss:
        print('MISSING:')
        for n in miss:
            print('  ', n)
    extra = [n for n in covered if n not in needs]
    if extra:
        print('NOT IN NEEDS (%d): %s' % (len(extra), ','.join(sorted(extra))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
