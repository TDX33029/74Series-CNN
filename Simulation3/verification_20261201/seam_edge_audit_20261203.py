"""Edge-aware seam audit.

A seam is only physically valid if the two connectors are on the two facing
edges of the gap:
  upper board bottom edge  <->  lower board top edge

Main channel J3(bottom)->J1(top) is valid on all seams.
Alt channel J4->J2 is only valid when J4 is on the upper board's bottom edge
and J2 is on the lower board's top edge.  At the two end seams this is false:
- first board: J4 is on the TOP edge (external/baseboard side)
- last board : J2 is on the BOTTOM edge (external/baseboard side)
"""
import json, os

BASE = r'D:\Document\tempPrj\74Series-CNN\Simulation3\.audit_probe'
OUT = r'D:\Document\tempPrj\74Series-CNN\Simulation3\verification_20261201\SEAM_EDGE_AUDIT_20261203.json'
POWER = {'GND', '+5V', '+VLED', 'VCC'}


def load(board):
    with open(os.path.join(BASE, f'pcb_{board}.json'), encoding='utf-8') as f:
        return json.load(f)


def comp(pcb, conn):
    for c in pcb['components']:
        if c['designator'] == conn:
            return c
    return None


def edge(c):
    if c['bbox']['maxY'] < 1000:
        return 'bottom'
    if c['bbox']['minY'] > 2000:
        return 'top'
    return 'mid'


def real_nets(c):
    out = set()
    for p in c['pads']:
        n = p.get('net')
        if n and n not in POWER and not n.startswith('SPARE'):
            out.add(n)
    return out


def main():
    audit = json.load(open(os.path.join(BASE, 'net_audit.json'), encoding='utf-8'))
    rows = []
    for s in audit['seams']:
        pu, pl = load(s['upper']), load(s['lower'])
        u3, u4, l1, l2 = comp(pu, 'J3'), comp(pu, 'J4'), comp(pl, 'J1'), comp(pl, 'J2')
        main_valid = edge(u3) == 'bottom' and edge(l1) == 'top'
        alt_valid = edge(u4) == 'bottom' and edge(l2) == 'top'
        rows.append({
            'upper': s['upper'], 'lower': s['lower'],
            'upper_edge': {'J3': edge(u3), 'J4': edge(u4)},
            'lower_edge': {'J1': edge(l1), 'J2': edge(l2)},
            'main_valid': main_valid,
            'alt_valid': alt_valid,
            'main_real': {'J3': len(real_nets(u3)), 'J1': len(real_nets(l1))},
            'alt_real': {'J4': len(real_nets(u4)), 'J2': len(real_nets(l2))},
        })

    invalid = [r for r in rows if not r['alt_valid']]
    invalid_real = [r for r in invalid if r['alt_real']['J4'] or r['alt_real']['J2']]
    summary = {
        'seams': len(rows),
        'main_valid': sum(1 for r in rows if r['main_valid']),
        'alt_valid': sum(1 for r in rows if r['alt_valid']),
        'alt_invalid': len(invalid),
        'alt_invalid_with_real_nets': len(invalid_real),
        'alt_invalid_real_upper_max': max((r['alt_real']['J4'] for r in invalid), default=0),
        'alt_invalid_real_lower_max': max((r['alt_real']['J2'] for r in invalid), default=0),
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'summary': summary, 'seams': rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
