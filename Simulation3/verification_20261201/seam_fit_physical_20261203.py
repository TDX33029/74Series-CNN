"""Seam fit using physical pad positions, not same pin numbers.

For every seam and both channels:
- if upper and lower connector layers are equal -> pure translation
- if different -> mirror the upper connector about its bbox Y center
- align the transformed upper pad centroid to the lower pad centroid
- for each lower pad, find the nearest upper pad (tol 0.1 mil)
- compare the net names at that physical point; also record which pin numbers meet

This avoids the circular "same pin number" comparison.
"""
import json, os, math

BASE = r'D:\Document\tempPrj\74Series-CNN\Simulation3\.audit_probe'
OUT = r'D:\Document\tempPrj\74Series-CNN\Simulation3\verification_20261201\SEAM_FIT_PHYSICAL_20261203.json'


def load(board):
    with open(os.path.join(BASE, f'pcb_{board}.json'), encoding='utf-8') as f:
        return json.load(f)


def component(pcb, conn):
    for c in pcb['components']:
        if c['designator'] == conn:
            return c
    return None


def pads(c):
    return [{'n': p['padNumber'], 'x': p['x'], 'y': p['y'],
             'net': p['net'], 'layer': p['layer']} for p in c['pads']]


def fit(uc, lc):
    up, lp = pads(uc), pads(lc)
    if uc['layer'] != lc['layer']:
        yc = (uc['bbox']['minY'] + uc['bbox']['maxY']) / 2.0
        for p in up:
            p['y'] = 2 * yc - p['y']
        mode = 'mirrorY'
    else:
        mode = 'translate'

    # centroid alignment (no pin-number reference)
    ux = sum(p['x'] for p in up) / len(up)
    uy = sum(p['y'] for p in up) / len(up)
    lx = sum(p['x'] for p in lp) / len(lp)
    ly = sum(p['y'] for p in lp) / len(lp)
    dx, dy = lx - ux, ly - uy
    for p in up:
        p['x'] += dx
        p['y'] += dy

    matched = 0
    same = 0
    cross_pin = 0
    maxerr = 0.0
    pairs = []
    for l in lp:
        # nearest upper pad at the same physical point
        best = min(up, key=lambda u: (u['x'] - l['x']) ** 2 + (u['y'] - l['y']) ** 2)
        err = math.hypot(best['x'] - l['x'], best['y'] - l['y'])
        if err <= 0.1:
            matched += 1
            maxerr = max(maxerr, err)
            if best['net'] == l['net']:
                same += 1
            if best['n'] != l['n']:
                cross_pin += 1
            pairs.append((l['n'], best['n'], l['net'], best['net']))

    return {
        'mode': mode,
        'upper_layer': uc['layer'],
        'lower_layer': lc['layer'],
        'pad_match': matched,
        'net_match': same,
        'cross_pin': cross_pin,
        'max_error_mil': round(maxerr, 6),
        'pairs': pairs,
    }


def main():
    audit = json.load(open(os.path.join(BASE, 'net_audit.json'), encoding='utf-8'))
    rows = []
    for s in audit['seams']:
        pcb_u = load(s['upper'])
        pcb_l = load(s['lower'])
        entry = {'upper': s['upper'], 'lower': s['lower']}
        for key, uc_name, lc_name in [('main', 'J3', 'J1'), ('alt', 'J4', 'J2')]:
            uc, lc = component(pcb_u, uc_name), component(pcb_l, lc_name)
            entry[key] = fit(uc, lc) if uc and lc else None
        rows.append(entry)

    summary = {
        'seams': len(rows),
        'groups': sum(1 for r in rows for k in ('main', 'alt') if r[k]),
        'main_pad_60': sum(1 for r in rows if r['main'] and r['main']['pad_match'] == 60),
        'main_net_60': sum(1 for r in rows if r['main'] and r['main']['net_match'] == 60),
        'alt_pad_60': sum(1 for r in rows if r['alt'] and r['alt']['pad_match'] == 60),
        'alt_net_60': sum(1 for r in rows if r['alt'] and r['alt']['net_match'] == 60),
        'mirror_groups': sum(1 for r in rows for k in ('main', 'alt')
                             if r[k] and r[k]['mode'] == 'mirrorY'),
        'translate_groups': sum(1 for r in rows for k in ('main', 'alt')
                                if r[k] and r[k]['mode'] == 'translate'),
        'cross_pin_groups': sum(1 for r in rows for k in ('main', 'alt')
                                if r[k] and r[k]['cross_pin']),
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'summary': summary, 'seams': rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
