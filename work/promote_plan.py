#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Promote an already-routed candidate plan into a board's plan_final.json.

`first_once` used to refuse any candidate with a single clearance slip, so a plan
that routes every net but grazes one pad by 0.4 mil was discarded in favour of an
older plan with a dozen unrouted nets (B08A-6: 215/215 routed, 1 error, thrown
away).  This promotes such a candidate after repairing just the guilty nets, and
refuses to install anything that still has clearance errors.

usage: promote_plan.py <board> <candidate_plan.json> [--dry]
"""
import json, os, shutil, subprocess, sys, time

sys.path.insert(0, 'work')
import fix_clearance as FC          # noqa: E402

MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


def boards():
    out = {}
    for mp in MANIFESTS:
        try:
            for b in json.load(open(mp, encoding='utf-8')):
                out[b['pcb_name']] = b
        except Exception:
            pass
    return out


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    name, cand = sys.argv[1], sys.argv[2]
    dry = '--dry' in sys.argv
    b = boards()[name]
    pf = os.path.join(b['outdir'], 'plan_final.json')
    v = FC.verify(b['dump'], cand, cand + '.verify.json')
    errs = v.get('errors') or []
    print('%s: candidate %d segs, %d clearance errors' % (name, v.get('total_segments') or 0,
                                                          len(errs)), flush=True)
    src = cand
    if errs:
        nets = []
        for e in errs:
            n0 = e.split(':')[0].strip()
            if n0 and n0 not in nets:
                nets.append(n0)
        print('   nets to repair: %s' % nets, flush=True)
        got = None
        for tag, pad, trk, vt in (('tight', 12, 10.6, 21.5), ('loose', 10, 10.5, 22.0)):
            r = FC.attempt(b, cand, nets, 'promote' + tag, pad, trk, vt)
            if r:
                print('   [%s] -> %d errors, %s failed' % (tag, r[0], r[1]), flush=True)
                if r[0] == 0:
                    got = r[2]
                    break
        if not got:
            print('   REFUSED: still has clearance errors', flush=True)
            return 1
        src = got
    if dry:
        print('   dry: would install %s' % src, flush=True)
        return 0
    shutil.copy2(pf, pf + '.bak_promote_' + time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(src, pf)
    shutil.copy2(src + '.verify.json', os.path.join(b['outdir'], 'plan_final_verify.json'))
    shutil.copy2(src + '.verify.json', pf + '.verify.json')
    pl = json.load(open(pf, encoding='utf-8'))
    fail = [e['net'] for e in pl if e.get('failed') or not e.get('lines')]
    print('   installed: %d nets, %d without lines' % (len(pl), len(fail)), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
