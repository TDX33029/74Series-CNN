#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent connector audit, take 2 -- anchor-derived seam offset.

Take 1 (indep_conn_audit.py) picked the offset per pair as the *mode of pairwise
pad offsets*.  That is ambiguous: the pad pattern is periodic (100 mil in x,
220.5 mil in y), so any grid-shift of the true offset collects exactly as many
votes as the truth and `most_common` may return the wrong one -- which maps pads
onto pads while permuting pin numbers, producing bogus "pin order swap" verdicts.

Here the offset comes from the connector *anchors* (one unambiguous datum per
connector), which is also where the physical seam offset comes from:

    off = anchor(upper J3/J4) - anchor(lower J1/J2)

Then pads are matched within TOL and pin names/nets compared only for pads that
physically coincide.

usage: indep_conn_audit2.py [--json out.json]
"""
import collections, json, math, sys

SNAP = 'work/SYSTEM_VERIFY_20261204/connector_pads_fresh.json'
SPLIT = 'tools/split_rebuild_20261126/.work/auth/split_projects.json'
GROUPS = ['B05A_POOL1', 'B06A_CONV2', 'B07A_POOL2', 'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']
TOL = 0.5
POWER = ('GND', '+5V', '+VLED')


def load():
    d = json.load(open(SNAP, encoding='utf-8'))
    boards = {}
    for b in d:
        conns = {}
        for c in b['connectors']:
            pads = [dict(n=str(p['n']).strip(), net=(p.get('net') or ''),
                         x=float(p['x']), y=float(p['y']))
                    for p in c['pads']]
            conns[c['designator']] = dict(layer=c['layer'], pads=pads,
                                          fp=c['footprint']['name'],
                                          x=float(c['x']), y=float(c['y']))
        boards[b['board']] = conns
    return boards


def order(group, sp):
    names = list((sp.get(group) or {}).get('boards') or [])

    def key(n):
        tail = n.rsplit('-', 1)[-1].split('_')[0]
        return int(tail) if tail.isdigit() else 0
    return sorted(names, key=key)


def match(up, low, off):
    out = []
    for a in up:
        tx, ty = a['x'] - off[0], a['y'] - off[1]
        best, bd = None, 1e9
        for b in low:
            d = math.hypot(b['x'] - tx, b['y'] - ty)
            if d < bd:
                best, bd = b, d
        out.append((a, best, bd))
    coincident = [(a, b, bd) for a, b, bd in out if bd <= TOL]
    return coincident, max([bd for _, _, bd in coincident] or [0.0])


def isp(n):
    return n in POWER


def main():
    boards = load()
    sp = json.load(open(SPLIT, encoding='utf-8'))
    res = []
    totals = collections.Counter()
    for g in GROUPS:
        names = order(g, sp)
        for i in range(len(names) - 1):
            A, B = names[i], names[i + 1]
            for ju, jl in (('J3', 'J1'), ('J4', 'J2')):
                u = (boards.get(A) or {}).get(ju)
                l = (boards.get(B) or {}).get(jl)
                if not u or not l:
                    totals['MISSING'] += 1
                    res.append(dict(group=g, up=A, low=B, up_j=ju, low_j=jl,
                                    verdict='MISSING'))
                    continue
                off = (round(u['x'] - l['x'], 4), round(u['y'] - l['y'], 4))
                m, worst = match(u['pads'], l['pads'], off)
                same = sum(1 for a, b, _ in m if a['n'] == b['n'])
                mism = [dict(pin_u=a['n'], net_u=a['net'], pin_l=b['n'], net_l=b['net'],
                             d=round(dd, 3))
                        for a, b, dd in m
                        if a['net'] != b['net'] and not isp(a['net'])]
                # pins of the upper connector that land on a *different* pin number
                land = [dict(pin_u=a['n'], net_u=a['net'], pin_l=b['n'], net_l=b['net'])
                        for a, b, _ in m if a['n'] != b['n']]
                up_sig = sum(1 for p in u['pads'] if p['net'] and not isp(p['net']))
                lo_sig = sum(1 for p in l['pads'] if p['net'] and not isp(p['net']))
                if len(m) >= 60 and same == 60 and not mism:
                    v = 'PASS'
                elif len(m) >= 60 and same < 60:
                    v = 'PIN_ORDER_SWAP'
                elif len(m) < 60:
                    v = 'NO_GEOMETRY'
                else:
                    v = 'NET_MISMATCH'
                totals[v] += 1
                res.append(dict(group=g, up=A, low=B, up_j=ju, low_j=jl, verdict=v,
                                matched=len(m), same_pin=same, off=off,
                                worst=round(worst, 4),
                                up_sig=up_sig, low_sig=lo_sig,
                                net_mismatch=len(mism),
                                examples=mism[:6], landing=land[:8],
                                up_layer=u['layer'], low_layer=l['layer']))

    print('pairs %d  %s' % (len(res), dict(totals)))
    print('\nper group:')
    for g in GROUPS:
        rr = [r for r in res if r['group'] == g]
        c = collections.Counter(r['verdict'] for r in rr)
        sig = sum(1 for r in rr if (r.get('up_sig') or 0) or (r.get('low_sig') or 0))
        print('  %-12s pairs=%2d PASS=%2d SWAP=%d NETMM=%d NOGEO=%d signal_pairs=%d'
              % (g, len(rr), c['PASS'], c['PIN_ORDER_SWAP'], c['NET_MISMATCH'],
                 c['NO_GEOMETRY'], sig))

    print('\nall pairs:')
    for r in res:
        if r['verdict'] == 'MISSING':
            print('  %s %s -> %s %s MISSING' % (r['up'], r['up_j'], r['low'], r['low_j']))
            continue
        print('  %-22s %s -> %-22s %s  %-14s match=%2d samePin=%2d netmm=%2d '
              'off=(%.1f,%.1f) worst=%.2f sig=%d/%d L%d->L%d'
              % (r['up'], r['up_j'], r['low'], r['low_j'], r['verdict'],
                 r['matched'], r['same_pin'], r['net_mismatch'], r['off'][0],
                 r['off'][1], r['worst'], r['up_sig'], r['low_sig'],
                 r['up_layer'], r['low_layer']))

    print('\npin-landing detail for PIN_ORDER_SWAP pairs:')
    for r in res:
        if r['verdict'] != 'PIN_ORDER_SWAP':
            continue
        print('  %s %s -> %s %s  net mismatches=%d' % (r['up'], r['up_j'],
                                                       r['low'], r['low_j'],
                                                       r['net_mismatch']))
        for e in r['examples']:
            print('     pin %-3s %-22s  meets  pin %-3s %-22s  (d=%.2f)'
                  % (e['pin_u'], e['net_u'], e['pin_l'], e['net_l'], e['d']))
        pins = sorted({e['pin_u'] for e in r['examples']}, key=lambda s: int(s))
        print('     affected upper pin numbers: %s' % pins)

    # ---- power-pin pattern / empty pads / signal-less connectors
    bad_pwr, empty, allspare, nconn = [], 0, 0, 0
    for bn, conns in boards.items():
        for jn, c in conns.items():
            if len(c['pads']) != 60:
                continue
            nconn += 1
            pins = {p['n']: p['net'] for p in c['pads']}
            want = {}
            want.update({str(k): 'GND' for k in range(1, 5)})
            want.update({str(k): '+5V' for k in range(5, 9)})
            want.update({str(k): '+VLED' for k in range(9, 11)})
            if any(pins.get(k) != v for k, v in want.items()):
                bad_pwr.append((bn, jn, {k: pins.get(k) for k in want}))
            empty += sum(1 for p in c['pads'] if not p['net'])
            nonpwr = [p['net'] for p in c['pads'] if p['net'] and not isp(p['net'])]
            if not nonpwr:
                allspare += 1
            elif all(n.startswith('SPARE') for n in nonpwr):
                pass
    print('\n60p connectors %d | power-pin violations %d | empty pads %d | '
          'connectors with no signal net %d' % (nconn, len(bad_pwr), empty, allspare))
    for x in bad_pwr[:5]:
        print('  ', x)

    if '--json' in sys.argv:
        out = sys.argv[sys.argv.index('--json') + 1]
        json.dump(dict(pairs=res, totals=dict(totals), power_violations=bad_pwr,
                       empty_pads=empty, no_signal=allspare, connectors=nconn),
                  open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', out)


if __name__ == '__main__':
    main()
