#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Drop the copper of nets that land on a connector which was physically moved.

P3 moved J2 of the four end boards from the bottom edge (layer 1) to the top
edge (layer 2).  Their plans were routed against the old pad positions, so every
net that used to end on J2 now draws a 20-30 segment run to a pad that no longer
exists there.  All those nets are SPARE_xx filler (the splitter's connector
padding), never functional nets, so the correct handling is to remove their
copper instead of writing tracks to nowhere.

usage: drop_j2_nets.py "B05A-4_POOL1_PCB,..." [--dry]
"""
import json, os, shutil, sys, time

MANIFESTS = ('work/campaign_manifest.json',)
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    return json.load(open(p, encoding='utf-8'))


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    names = [x.strip() for x in sys.argv[1].split(',') if x.strip()]
    dry = '--dry' in sys.argv
    man = {}
    for mp in MANIFESTS:
        for b in jl(mp):
            man[b['pcb_name']] = b
    b04 = '.work_b04r_all_20261202/manifest_route.json'
    if os.path.exists(b04):
        for b in jl(b04):
            man[b['pcb_name']] = b
    for name in names:
        b = man.get(name)
        if not b:
            print('%s: unknown' % name)
            continue
        d = jl(b['dump'])
        j2 = [c for c in (d.get('components') or [])
              if str(c.get('designator', '')).upper() == 'J2']
        if not j2:
            print('%s: no J2' % name)
            continue
        j2nets = {(p.get('net') or '') for p in (j2[0].get('pads') or [])} - set(POWER) - {''}
        pf = os.path.join(b['outdir'], 'plan_final.json')
        plan = jl(pf)
        dropped, lines = [], 0
        for e in plan:
            if e['net'] in j2nets and (e.get('lines') or e.get('vias')):
                lines += len(e.get('lines') or [])
                dropped.append(e['net'])
                e['lines'] = []
                e['vias'] = []
                e['failed'] = True
                e['note'] = 'J2 moved to top edge by P3; filler net copper removed'
        print('%-18s J2 nets=%d  dropping %d nets / %d segs -> %s'
              % (name, len(j2nets), len(dropped), lines, ','.join(sorted(dropped))[:90]))
        if dry or not dropped:
            continue
        bak = pf + '.bak_p3_' + time.strftime('%Y%m%d_%H%M%S')
        shutil.copy2(pf, bak)
        json.dump(plan, open(pf, 'w', encoding='utf-8'), ensure_ascii=False)
        print('   wrote %s (backup %s)' % (pf, os.path.basename(bak)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
