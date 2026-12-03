"""Recompute seam fit with the per-seam transform.

- 6 first seams in each group: upper J3 is on L2 -> mirrorY, then translate.
- 34 middle seams: pure translation.
- Same for the alternate J4->J2 channel (mirror at the last seams).
"""
import json, os, math

BASE = r'D:\Document\tempPrj\74Series-CNN\Simulation3\.audit_probe'
AUDIT = os.path.join(BASE, 'net_audit.json')


def component(board, conn):
    with open(os.path.join(BASE, f'pcb_{board}.json'), encoding='utf-8') as f:
        pcb = json.load(f)
    for c in pcb['components']:
        if c['designator'] == conn:
            return c
    return None


def pad_map(c):
    return {p['padNumber']: (p['x'], p['y'], p['net']) for p in c['pads']}


def fit(uc, lc):
    pads_u, pads_l = pad_map(uc), pad_map(lc)
    candidates = [('translate', pads_u)]
    yc = (uc['bbox']['minY'] + uc['bbox']['maxY']) / 2
    candidates.append(('mirrorY', {n: (x, 2 * yc - y, net)
                                   for n, (x, y, net) in pads_u.items()}))
    best = None
    for mode, pp in candidates:
        x0, y0, _ = pp['1']
        x1, y1, _ = pads_l['1']
        dx, dy = x1 - x0, y1 - y0
        errs = []
        same = 0
        for n in pp:
            if n not in pads_l:
                continue
            ux, uy, un = pp[n]
            lx, ly, ln = pads_l[n]
            errs.append(math.hypot(ux + dx - lx, uy + dy - ly))
            same += (un == ln)
        maxerr = max(errs) if errs else 999
        exact = sum(1 for e in errs if e <= 0.1)
        score = (exact, same, -maxerr)
        if best is None or score > best[0]:
            best = (score, mode, exact, same, maxerr)
    return best


def main():
    audit = json.load(open(AUDIT, encoding='utf-8'))
    rows = []
    for s in audit['seams']:
        entry = {'upper': s['upper'], 'lower': s['lower']}
        for upper_conn, lower_conn, key in [('J3', 'J1', 'main'), ('J4', 'J2', 'alt')]:
            uc, lc = component(s['upper'], upper_conn), component(s['lower'], lower_conn)
            if not uc or not lc:
                entry[key] = None
                continue
            _, mode, exact, same, maxerr = fit(uc, lc)
            entry[key] = {
                'mode': mode,
                'pad_match': exact,
                'net_match': same,
                'pins': len(pad_map(uc)),
                'max_error_mil': round(maxerr, 4),
            }
        rows.append(entry)

    out = {
        'generated': '2026-12-03',
        'seams': rows,
        'summary': {
            'seams': len(rows),
            'main_pad_60': sum(1 for r in rows if r['main'] and r['main']['pad_match'] == 60),
            'main_net_60': sum(1 for r in rows if r['main'] and r['main']['net_match'] == 60),
            'alt_pad_60': sum(1 for r in rows if r['alt'] and r['alt']['pad_match'] == 60),
            'alt_net_60': sum(1 for r in rows if r['alt'] and r['alt']['net_match'] == 60),
        },
    }
    target = os.path.join(os.path.dirname(AUDIT), '..', 'verification_20261201',
                          'SEAM_FIT_CORRECTED_20261203.json')
    target = os.path.abspath(target)
    with open(target, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out['summary'], ensure_ascii=False))


if __name__ == '__main__':
    main()
