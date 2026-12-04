#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent recompute of the B05-B10 60p connector install audit.

Deliberately does NOT import or reuse audit_b05_b10_install.py /
verify_b05_b10_install.py: the offset between two boards is derived from the pad
sets themselves (mode of pairwise offsets), not from a hard-coded dy, and the
pin/net comparison happens only on pads that physically coincide.

usage: indep_conn_audit.py [--json out.json]
"""
import collections, json, math, sys

SNAP = 'work/SYSTEM_VERIFY_20261204/connector_pads_fresh.json'
SPLIT = 'tools/split_rebuild_20261126/.work/auth/split_projects.json'
GROUPS = ['B05A_POOL1', 'B06A_CONV2', 'B07A_POOL2', 'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']
TOL = 0.5


def load():
    d = json.load(open(SNAP, encoding='utf-8'))
    boards = {}
    for b in d:
        conns = {}
        for c in b['connectors']:
            pads = [dict(n=str(p['n']).strip(), net=(p.get('net') or ''),
                         x=float(p['x']), y=float(p['y']), layer=p['layer'])
                    for p in c['pads']]
            conns[c['designator']] = dict(layer=c['layer'], pads=pads,
                                          fp=c['footprint']['name'], x=c['x'], y=c['y'])
        boards[b['board']] = conns
    return boards


def order(group):
    sp = json.load(open(SPLIT, encoding='utf-8'))
    names = list((sp.get(group) or {}).get('boards') or [])
    if not names:
        return []
    # the split file stores them 1..N; verify the suffix order agrees
    def key(n):
        tail = n.rsplit('-', 1)[-1].split('_')[0]
        return int(tail) if tail.isdigit() else 0
    s = sorted(names, key=key)
    assert s == names[:len(s)], (group, 'dict order differs from numeric order')
    return s


def mode_offset(up, low, step=0.5):
    """Most common (dx,dy) taking a lower pad onto an upper pad."""
    votes = collections.Counter()
    for a in up:
        for b in low:
            dx, dy = round((a['x'] - b['x']) / step) * step, round((a['y'] - b['y']) / step) * step
            votes[(dx, dy)] += 1
    if not votes:
        return None, 0
    (dx, dy), cnt = votes.most_common(1)[0]
    return (dx, dy), cnt


def match(up, low, off):
    """upper pads -> the lower pad that physically coincides."""
    out = []
    for a in up:
        tx, ty = a['x'] - off[0], a['y'] - off[1]
        best, bd = None, 1e9
        for b in low:
            d = math.hypot(b['x'] - tx, b['y'] - ty)
            if d < bd:
                best, bd = b, d
        if bd <= TOL:
            out.append((a, best, bd))
    return out


def is_power(net):
    return net in ('GND', '+5V', '+VLED')


def main():
    boards = load()
    res = []
    totals = collections.Counter()
    for g in GROUPS:
        names = order(g)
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
                off, votes = mode_offset(u['pads'], l['pads'])
                m = match(u['pads'], l['pads'], off) if off else []
                same_n = sum(1 for a, b, _ in m if a['n'] == b['n'])
                sig_mismatch = [dict(pin_u=a['n'], net_u=a['net'],
                                     pin_l=b['n'], net_l=b['net'])
                                for a, b, _ in m
                                if a['net'] != b['net'] and not is_power(a['net'])]
                up_sig = sum(1 for p in u['pads'] if p['net'] and not is_power(p['net']))
                lo_sig = sum(1 for p in l['pads'] if p['net'] and not is_power(p['net']))
                if len(m) >= 60 and same_n == 60 and not sig_mismatch:
                    v = 'PASS'
                elif len(m) >= 60 and same_n < 60:
                    v = 'PIN_ORDER_SWAP'
                elif len(m) < 60:
                    v = 'NO_GEOMETRY'
                else:
                    v = 'NET_MISMATCH'
                totals[v] += 1
                res.append(dict(group=g, up=A, low=B, up_j=ju, low_j=jl, verdict=v,
                                matched=len(m), same_pin=same_n, off=off, votes=votes,
                                up_layer=u['layer'], low_layer=l['layer'],
                                up_sig=up_sig, low_sig=lo_sig,
                                sig_mismatch=len(sig_mismatch),
                                examples=sig_mismatch[:4]))
    print(f'pairs {len(res)}')
    for k in ('PASS', 'PIN_ORDER_SWAP', 'NET_MISMATCH', 'NO_GEOMETRY', 'MISSING'):
        print(f'  {k:15s} {totals[k]}')
    # per-group table
    print('\nper group:')
    for g in GROUPS:
        rr = [r for r in res if r['group'] == g]
        c = collections.Counter(r['verdict'] for r in rr)
        sig = sum(1 for r in rr if r.get('up_sig') or r.get('low_sig'))
        print(f'  {g:12s} pairs={len(rr):2d} PASS={c["PASS"]:2d} SWAP={c["PIN_ORDER_SWAP"]} '
              f'NOGEO={c["NO_GEOMETRY"]} NETMM={c["NET_MISMATCH"]} signal_pairs={sig}')
    print('\nnon-PASS pairs:')
    for r in res:
        if r['verdict'] != 'PASS':
            print(f"  {r['up']} {r['up_j']} -> {r['low']} {r['low_j']}: {r['verdict']} "
                  f"matched={r.get('matched')} same_pin={r.get('same_pin')} "
                  f"off={r.get('off')} sig={r.get('up_sig')}/{r.get('low_sig')} "
                  f"layers={r.get('up_layer')}/{r.get('low_layer')}")
            for e in (r.get('examples') or [])[:3]:
                print('     ', e)
    # power-pin pattern + empty pads + all-spare connectors
    bad_pwr, empty, allspare, nconn = [], 0, 0, 0
    for bn, conns in boards.items():
        for jn, c in conns.items():
            if len(c['pads']) != 60:
                continue
            nconn += 1
            pins = {p['n']: p['net'] for p in c['pads']}
            want = {**{str(k): 'GND' for k in range(1, 5)},
                    **{str(k): '+5V' for k in range(5, 9)},
                    **{str(k): '+VLED' for k in range(9, 11)}}
            if any(pins.get(k) != v for k, v in want.items()):
                bad_pwr.append((bn, jn, {k: pins.get(k) for k in want}))
            empty += sum(1 for p in c['pads'] if not p['net'])
            if all(not p['net'] or is_power(p['net']) for p in c['pads']):
                allspare += 1
    print(f'\n60p connectors {nconn}; power-pin violations {len(bad_pwr)}; '
          f'empty pads {empty}; connectors with no signal at all {allspare}')
    for x in bad_pwr[:5]:
        print('  ', x)
    if '--json' in sys.argv:
        out = sys.argv[sys.argv.index('--json') + 1]
        json.dump(dict(pairs=res, totals=dict(totals), power_violations=bad_pwr,
                       empty_pads=empty, all_spare=allspare, connectors=nconn),
                  open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', out)


if __name__ == '__main__':
    main()
