#!/usr/bin/env python3
"""Merge nets from several independently legal runs into one legal plan.

Each run_*.json is legal on its own (verified with the analytic auditor), but
nets from different runs may clash with each other.  This tool adds a net only
when its copper is clear of everything accepted so far, using an incremental
pairwise check (no full re-audit per attempt).  The output is therefore legal
by construction and is re-audited at the end.
"""
import glob
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_plan
import verify5

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'
LAY = [1, 2, 15, 16, 17, 18]

TT = 4.02
GEN = 5.98
EDGE = 10.0


def log(*a, **kw):
    kw.pop('flush', None)
    print(*a, flush=True, **kw)


def bb(s):
    return (min(s['x1'], s['x2']), min(s['y1'], s['y2']),
            max(s['x1'], s['x2']), max(s['y1'], s['y2']))


def conflict(entry, acc_lines, acc_vias, pads, bbox):
    """True if this entry violates clearance against accepted copper/pads/edge."""
    w = float(entry.get('width') or 5.0)
    my_lines = [{'layer': LAY[e['Layer']], 'x1': e['X1'], 'y1': e['Y1'],
                 'x2': e['X2'], 'y2': e['Y2'], 'w': w} for e in entry['lines']]
    my_vias = [{'x': v[0], 'y': v[1], 'd': 24.02} for v in entry.get('vias') or []]
    # ---- edge ----
    for s in my_lines:
        r = s['w'] / 2.0
        m = min(min(s['x1'], s['x2']) - bbox['minX'] - r,
                min(s['y1'], s['y2']) - bbox['minY'] - r,
                bbox['maxX'] - max(s['x1'], s['x2']) - r,
                bbox['maxY'] - max(s['y1'], s['y2']) - r)
        if m < EDGE - 1e-6:
            return 'edge-track'
    for v in my_vias:
        r = v['d'] / 2.0
        m = min(v['x'] - bbox['minX'] - r, v['y'] - bbox['minY'] - r,
                bbox['maxX'] - v['x'] - r, bbox['maxY'] - v['y'] - r)
        if m < EDGE - 1e-6:
            return 'edge-via'
    # ---- track vs accepted track ----
    for s in my_lines:
        sb = (min(s['x1'], s['x2']), min(s['y1'], s['y2']),
              max(s['x1'], s['x2']), max(s['y1'], s['y2']))
        for t in acc_lines:
            if t['layer'] != s['layer']:
                continue
            tb = bb(t)
            need = (s['w'] + t['w']) / 2.0 + TT
            if (sb[0] - need > tb[2] or tb[0] - need > sb[2] or
                    sb[1] - need > tb[3] or tb[1] - need > sb[3]):
                continue
            d = verify5.seg_seg_dist(s['x1'], s['y1'], s['x2'], s['y2'],
                                     t['x1'], t['y1'], t['x2'], t['y2'])
            if d - (s['w'] + t['w']) / 2.0 < TT - 1e-6:
                return 'track-track'
    # ---- track vs accepted via ----
    for s in my_lines:
        sb = (min(s['x1'], s['x2']), min(s['y1'], s['y2']),
              max(s['x1'], s['x2']), max(s['y1'], s['y2']))
        for v in acc_vias:
            r = v['d'] / 2.0
            need = s['w'] / 2.0 + r + GEN
            if not (sb[0] - need <= v['x'] <= sb[2] + need and
                    sb[1] - need <= v['y'] <= sb[3] + need):
                continue
            d = verify5.seg_pt_dist(s['x1'], s['y1'], s['x2'], s['y2'],
                                    v['x'], v['y'])
            if d - s['w'] / 2.0 - r < GEN - 1e-6:
                return 'track-via'
    # ---- via vs accepted track ----
    for v in my_vias:
        r = v['d'] / 2.0
        for t in acc_lines:
            tb = bb(t)
            need = t['w'] / 2.0 + r + GEN
            if not (tb[0] - need <= v['x'] <= tb[2] + need and
                    tb[1] - need <= v['y'] <= tb[3] + need):
                continue
            d = verify5.seg_pt_dist(t['x1'], t['y1'], t['x2'], t['y2'],
                                    v['x'], v['y'])
            if d - t['w'] / 2.0 - r < GEN - 1e-6:
                return 'via-track'
    # ---- via vs via ----
    for v in my_vias:
        for u in acc_vias:
            d = math.hypot(v['x'] - u['x'], v['y'] - u['y'])
            if d - v['d'] / 2.0 - u['d'] / 2.0 < GEN - 1e-6:
                return 'via-via'
    # ---- vs foreign pads ----
    for s in my_lines:
        sb = (min(s['x1'], s['x2']), min(s['y1'], s['y2']),
              max(s['x1'], s['x2']), max(s['y1'], s['y2']))
        li = LAY.index(s['layer'])
        for p in pads:
            if p['net'] == entry['net'] or li not in p['layers']:
                continue
            rad = max(p['shape'][1], p['shape'][2]) / 2.0 + GEN + s['w'] / 2.0 + 40
            if not (sb[0] - rad <= p['x'] <= sb[2] + rad and
                    sb[1] - rad <= p['y'] <= sb[3] + rad):
                continue
            d = verify5.seg_pad_dist(s['x1'], s['y1'], s['x2'], s['y2'], p,
                                     samples=200)
            if d - s['w'] / 2.0 < GEN - 1e-6:
                return 'track-pad'
    for v in my_vias:
        for p in pads:
            if p['net'] == entry['net']:
                continue
            rad = max(p['shape'][1], p['shape'][2]) / 2.0 + GEN + v['d'] / 2.0 + 20
            if not (abs(v['x'] - p['x']) < rad and abs(v['y'] - p['y']) < rad):
                continue
            d = verify5.pad_dist(v['x'], v['y'], p)
            if d - v['d'] / 2.0 < GEN - 1e-6:
                return 'via-pad'
    return None


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else WORK + '/plan_merged2.json'
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    board = verify5.Board(dump)
    pads = [p for p in board.pads if p['net']]
    bbox = board.bbox
    acc_lines = [{'layer': s['layer'], 'x1': s['x1'], 'y1': s['y1'],
                  'x2': s['x2'], 'y2': s['y2'], 'w': s['w']} for s in board.lines]
    acc_vias = [{'x': v['x'], 'y': v['y'], 'd': v['d']} for v in board.vias]

    files = sorted(glob.glob(WORK + '/run_*.json'))
    sources = []
    for f in files:
        try:
            arr = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        if arr:
            sources.append((len(arr), os.path.basename(f), arr))
    sources.sort(reverse=True)
    log('sources: ' + ', '.join('%s(%d)' % (f, n) for n, f, _ in sources))

    accepted = {}
    for n, f, arr in sources:
        added = 0
        for e in arr:
            if e['net'] in accepted:
                continue
            why = conflict(e, acc_lines, acc_vias, pads, bbox)
            if why:
                continue
            accepted[e['net']] = e
            w = float(e.get('width') or 5.0)
            for ln in e['lines']:
                acc_lines.append({'layer': LAY[ln['Layer']], 'x1': ln['X1'],
                                  'y1': ln['Y1'], 'x2': ln['X2'],
                                  'y2': ln['Y2'], 'w': w})
            for v in e.get('vias') or []:
                acc_vias.append({'x': v[0], 'y': v[1], 'd': 24.02})
            added += 1
        log('%-22s +%2d -> total %d' % (f, added, len(accepted)))

    final = sorted(accepted.values(), key=lambda e: e['net'])
    json.dump(final, open(out_path, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    res = audit_plan.audit(dump, final)
    log('\nFINAL AUDIT: ' + json.dumps(res['summary'], ensure_ascii=False))
    if res['clearance']:
        for x in sorted(res['clearance'], key=lambda t: t[1])[:10]:
            log('  CLR', x)
    miss = [n for n in targets if n not in accepted]
    log('covered %d/%d ; MISSING %d: %s' %
        (len(accepted), len(targets), len(miss),
         ','.join(n.replace('/B08_S09_FC1/', '') for n in miss)))
    log('plan -> %s' % out_path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
