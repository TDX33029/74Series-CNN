#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Seam checker for stacked 60p connectors (S1-S5), the group-level gate
proposed in work/SYSTEM_VERIFY_20261204/MAIN_OPINION_FOR_RECONCILE.md.

One seam = two connector pairs between board A and board B:

    A.J3 <-> B.J1
    A.J4 <-> B.J2

S1  the SAME offset must serve both halves; it is derived from A.J3->B.J1
    anchors, so nothing is hard-coded
S2  pads coincide 60/60 at that offset (max nearest-neighbour <= 0.05 mil)
S3  the coinciding pads carry the same pin number 60/60
S4  the coinciding pads carry the same net, power included
S5  the mating connectors are on the same layer

On S5: this is NOT written in the B3 rules; it is a property of the footprint.
Vertically mirroring the connector (L1 -> L2 at the same anchor) keeps the pad
*set* identical but swaps the two pin rows, so pin 2k lands where 2k-1 is
(x is unchanged: pin 30 sits at x=1918 on both layers, y=315.7 vs y=95.2).
Overlaying an L1 connector on an L2 one therefore permutes pin numbers, and
S3 catches it.  S5 is kept as the leading indicator that says *why*.

Scope: B06 is skipped by the user's decision, so the default group list is the
active batch.  `--all` adds B06A (known-defect baseline).

Reading is from a pad snapshot (the JSON shape of
work/SYSTEM_VERIFY_20261204/connector_pads_fresh.json); never talks to the EDA.

usage: verify_seam.py [--snap F] [--split F] [--json OUT] [--all]
                      [--groups a,b] [--waive "A|J4->J2,..."]
                      [--allow-spare-names] [--layers "J3->J1=1,1;J4->J2=2,2"]
                      [--no-layer-check]
exit : 0 every seam PASS (or explicitly waived); 1 anything else

Net comparison is strict by default: ANY name difference on a coinciding pad
fails the seam, SPARE<->SPARE included (a differing SPARE name still means the
two halves are not the same physical layout).  `--allow-spare-names` relaxes
only SPARE<->SPARE, and is reported as such.
"""
import collections, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, 'connector_pads_fresh.json')
SPLIT = 'tools/split_rebuild_20261126/.work/auth/split_projects.json'
ACTIVE = ['B05A_POOL1', 'B07A_POOL2', 'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']
SKIPPED = ['B06A_CONV2']           # user decided to skip this group

TOL_PAD = 0.05        # mil, B3 "position identical"
TOL_OFF = 0.05        # mil, S1
FULL = 60             # pads per connector
POWER = ('GND', '+5V', '+VLED')


def is_power(n):
    return n in POWER


def is_spare(n):
    return n.startswith('SPARE')


def functional(nets):
    return [n for n in nets if n and not is_power(n) and not is_spare(n)]


def load_snapshot(path):
    boards = {}
    for b in json.load(open(path, encoding='utf-8')):
        conns = {}
        for c in b['connectors']:
            conns[c['designator']] = dict(
                layer=c['layer'], x=float(c['x']), y=float(c['y']),
                pads=[dict(n=str(p['n']).strip(), net=(p.get('net') or ''),
                           x=float(p['x']), y=float(p['y'])) for p in c['pads']])
        boards[b['board']] = conns
    return boards


def board_order(group, split):
    names = list((split.get(group) or {}).get('boards') or [])

    def key(n):
        tail = n.rsplit('-', 1)[-1].split('_')[0]
        return int(tail) if tail.isdigit() else 0
    return sorted(names, key=key)


def match(up, low, off):
    out = []
    for a in up['pads']:
        tx, ty = a['x'] - off[0], a['y'] - off[1]
        best, bd = None, float('inf')
        for b in low['pads']:
            d = math.hypot(b['x'] - tx, b['y'] - ty)
            if d < bd:
                best, bd = b, d
        out.append((a, best, bd))
    return out


def check_half(up, low, off, spare_ok=False):
    pairs = match(up, low, off)
    coincident = [(a, b, d) for a, b, d in pairs if d <= TOL_PAD]
    worst = max([d for _, _, d in coincident] or [0.0])
    same_pin = sum(1 for a, b, _ in coincident if a['n'] == b['n'])
    net_bad = [dict(pin_u=a['n'], net_u=a['net'], pin_l=b['n'], net_l=b['net'],
                    d=round(d, 3))
               for a, b, d in coincident if a['net'] != b['net']]
    # SPARE<->SPARE name differences are electrically harmless filler; they are
    # only tolerated when the caller asks for it (`--allow-spare-names`).
    hard_bad = [x for x in net_bad if not (is_spare(x['net_u']) and is_spare(x['net_l']))]
    judged = hard_bad if spare_ok else net_bad
    hit_up = {a['n'] for a, _, _ in coincident}
    hit_lo = {b['n'] for _, b, _ in coincident}
    miss_up = len(functional([p['net'] for p in up['pads'] if p['n'] not in hit_up]))
    miss_lo = len(functional([p['net'] for p in low['pads'] if p['n'] not in hit_lo]))
    return dict(matched=len(coincident), same_pin=same_pin, worst=round(worst, 4),
                net_mismatch=len(net_bad), net_judged=len(judged),
                net_hard=len(hard_bad), spare_tolerated=spare_ok,
                examples=(judged or net_bad)[:6],
                functional_upper=len(functional([p['net'] for p in up['pads']])),
                functional_lower=len(functional([p['net'] for p in low['pads']])),
                functional_missing=miss_up + miss_lo,
                layers=[up['layer'], low['layer']])


def verdict(half, off_ok, expect_layers=None):
    if not off_ok:
        return 'SEAM_OFFSET_MISMATCH'
    if half['matched'] < FULL:
        return 'NO_COINCIDENT_PADS'
    if half['same_pin'] < FULL:
        return 'PIN_ORDER_SWAP'
    if half['net_judged']:
        return 'NET_MISMATCH'
    if expect_layers is not None and tuple(half['layers']) != tuple(expect_layers):
        return 'LAYER_MISMATCH'
    return 'PASS'


def main():
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default
    snap = opt('--snap', SNAP)
    split = json.load(open(opt('--split', SPLIT), encoding='utf-8'))
    if '--groups' in argv:
        groups = opt('--groups', '').split(',')
    elif '--all' in argv:
        groups = ACTIVE + SKIPPED
    else:
        groups = ACTIVE
    waivers = set(x.strip() for x in opt('--waive', '').split(',') if x.strip())
    spare_ok = '--allow-spare-names' in argv
    # S5 expectation: layer pair each half must sit on.  "Same layer" is NOT a
    # B3 rule; it is this board family's assembly choice, because the footprint
    # mirror (L1<->L2 at the same anchor) swaps the two pin rows and would
    # otherwise permute pin numbers.  Override with e.g.
    #   --layers "J3->J1=2,1;J4->J2=2,2"     or disable with --no-layer-check
    exp_layers = {'J3->J1': (1, 1), 'J4->J2': (2, 2)}
    for item in (opt('--layers', '') or '').split(';'):
        if '=' in item:
            k, v = item.split('=', 1)
            exp_layers[k.strip()] = tuple(int(x) for x in v.split(','))
    if '--no-layer-check' in argv:
        exp_layers = {}
    boards = load_snapshot(snap)

    seams, totals = [], collections.Counter()
    for g in groups:
        names = board_order(g, split)
        for i in range(len(names) - 1):
            A, B = names[i], names[i + 1]
            row = dict(group=g, a=A, b=B)
            try:
                j3, j1 = boards[A]['J3'], boards[B]['J1']
                j4, j2 = boards[A]['J4'], boards[B]['J2']
            except KeyError as e:
                row.update(error='missing connector %s' % e)
                seams.append(row)
                totals['seam_FAIL'] += 1
                continue
            off = (round(j3['x'] - j1['x'], 4), round(j3['y'] - j1['y'], 4))
            off_b = (round(j4['x'] - j2['x'], 4), round(j4['y'] - j2['y'], 4))
            off_ok = math.hypot(off[0] - off_b[0], off[1] - off_b[1]) <= TOL_OFF
            f = check_half(j3, j1, off, spare_ok)   # front half defines the offset
            b = check_half(j4, j2, off, spare_ok)   # back half MUST reuse it
            vf = verdict(f, True, exp_layers.get('J3->J1'))
            vb = verdict(b, off_ok, exp_layers.get('J4->J2'))
            half = []
            for tag, v, h in (('J3->J1', vf, f), ('J4->J2', vb, b)):
                key = '%s|%s->%s' % (A, tag.split('->')[0], B)
                waived = key in waivers
                v2 = ('WAIVED(%s)' % v) if waived else v
                half.append(dict(tag=tag, verdict=v2, waive_key=key,
                                 expect_layers=exp_layers.get(tag), **h))
                if v != 'PASS' and not waived:
                    totals['seam_FAIL'] += 1
                totals['half_' + v] += 1
            row.update(off=off, off_back=off_b, off_ok=off_ok, halves=half,
                       clean=all(h['verdict'] == 'PASS' or
                                 h['verdict'].startswith('WAIVED') for h in half))
            totals['seams'] += 1
            if row['clean']:
                totals['seam_PASS'] += 1
            seams.append(row)

    print('groups %s  spare_names=%s  expect_layers=%s'
          % (','.join(groups), 'tolerant' if spare_ok else 'strict', exp_layers))
    print('seams %d  clean %d  failed halves %d'
          % (totals['seams'], totals['seam_PASS'], totals['seam_FAIL']))
    for k in sorted(totals):
        if k.startswith('half_'):
            print('  %-28s %d' % (k, totals[k]))
    print('\nbroken halves:')
    for r in seams:
        if 'error' in r:
            print('  %s %s->%s : %s' % (r['group'], r['a'], r['b'], r['error']))
            continue
        if r['clean']:
            continue
        print('  %s -> %s   offset front=%s back=%s ok=%s'
              % (r['a'], r['b'], r['off'], r['off_back'], r['off_ok']))
        for h in r['halves']:
            if h['verdict'] == 'PASS':
                continue
            print('    %-8s %-24s match=%2d samePin=%2d netMM=%2d hard=%d missFunc=%d '
                  'layers=%s  waive="%s"'
                  % (h['tag'], h['verdict'], h['matched'], h['same_pin'],
                     h['net_mismatch'], h['net_hard'], h['functional_missing'],
                     h['layers'], h['waive_key']))
            for e in h['examples'][:3]:
                print('        %-4s %-26s <-> %-4s %-26s' % (e['pin_u'], e['net_u'],
                                                            e['pin_l'], e['net_l']))

    if '--json' in argv:
        out = argv[argv.index('--json') + 1]
        json.dump(dict(groups=groups, seams=seams, totals=dict(totals)),
                  open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('\nwrote', out)

    ok = totals['seam_FAIL'] == 0 and not any('error' in r for r in seams)
    print('\nRESULT: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
