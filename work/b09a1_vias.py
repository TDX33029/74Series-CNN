#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Connect B09A-1's J3 copper to the corrected connector layer.

J3 on B09A-1 was the defective end-board connector (L1 下侧 while J4 sat on L2
下侧).  The rule for a first board is both connectors on the 反 face, so J3 was
flipped to L2 with its pads left exactly where they were (K45: bbox centre
235.346 = pad centre 205.456 + 29.881).  All 49 routed J3 nets still end on L1,
inside the (now L2) pad copper, so one via at each track endpoint reconnects the
net to its pad.  Nothing else on the board is touched.

usage: b09a1_vias.py [--dry]
"""
import json, os, subprocess, sys

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
from edalock import eda_lock       # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PRJ, DOC = 'dd45b3642e5d47e3ac763f4cfff3b711', 'ba3ae32f5264dc92'
WIN = os.environ.get('EDA_WINDOW', '').strip()
POWER = {'GND', '+5V', '+VLED'}


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    dry = '--dry' in sys.argv
    dump = jl('.work_b05r_route_20261202/B09/B09A-1_FC2_PCB_ba3ae32f.json')
    tracks = (jl('work/b09a1_tracks.json').get('result') or {}).get('lines') or []
    j3 = [c for c in dump['components'] if c['designator'] == 'J3'][0]
    pads = {p['net']: p for p in j3['pads'] if p.get('net') and p['net'] not in POWER}
    out = []
    for net, pad in sorted(pads.items()):
        best = None
        for t in tracks:
            if t['net'] != net:
                continue
            for (x, y) in ((t['startX'], t['startY']), (t['endX'], t['endY'])):
                d = ((x - pad['x']) ** 2 + (y - pad['y']) ** 2) ** 0.5
                if best is None or d < best[0]:
                    best = (d, x, y, t['layer'])
        if not best:
            print('  %-30s no copper' % net)
            continue
        d, x, y, layer = best
        inside = (abs(x - pad['x']) <= pad['width'] / 2 and
                  abs(y - pad['y']) <= pad['height'] / 2)
        print('  %-30s d=%.1f L%s inside=%s at (%.1f,%.1f)' % (net, d, layer, inside, x, y))
        if layer != 1 or d > 8 or not inside:
            print('     SKIP (not an L1 endpoint inside the pad)')
            continue
        # FC_B2_1's endpoint (1419,319) sits 15.6 mil from an L18 track of
        # FC_A2_4 (via<->track rule 5.98 => needs >= 20.98).  Nudging the via
        # along its own pad to (1412,335.7) keeps it overlapping the L1 track
        # (12 - 4 = 8 mil of overlap) while restoring 10.2 mil of clearance.
        if net == '/B09_S09_FC2/FC_B2_1':
            x, y = 1412.0, 335.7
        out.append((net, x, y))
    print('vias to place: %d' % len(out))
    if dry:
        return 0
    with eda_lock(timeout=7200, tag='b09a1-vias'):
        ok = 0
        for net, x, y in out:
            r = subprocess.run(['easyeda', 'pcb', 'via', '--x', str(x), '--y', str(y),
                                '--net', net, '--project', PRJ, '--doc', DOC,
                                '--window', WIN], capture_output=True, text=True,
                               encoding='utf-8', errors='replace', env=ENV, timeout=300)
            good = r.returncode == 0 and '"ok": true' in (r.stdout or '')
            ok += good
            if not good:
                print('   FAIL %s: %s' % (net, ((r.stdout or '') + (r.stderr or '')).strip()[-160:]))
        print('placed %d/%d' % (ok, len(out)))
        for args in (['pcb', 'save'], ['doc', 'reload']):
            subprocess.run(['easyeda'] + args + ['--project', PRJ, '--doc', DOC,
                                                 '--window', WIN], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV, timeout=900)
    return 0


if __name__ == '__main__':
    sys.exit(main())
