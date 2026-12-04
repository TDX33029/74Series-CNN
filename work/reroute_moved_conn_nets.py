#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-route the nets whose connector pads moved (B05A-1 J3/J4, B05A-4 J2).

Moving a connector invalidates the copper that used to reach its old pads: on
B05A-1 the layer change (L1 -> L2) and the J4 move (下侧 -> 上侧, 2817 mil) both
leave track ends floating; B05A-4's J2 moved from 上侧 to 下侧.  Those nets are
ripped out of the plan and re-routed against the remaining plan copper with the
new pads, then the result is verified offline.  Nothing is written to EDA here.

usage: reroute_moved_conn_nets.py <board> <connector,connector> [--apply-plan out]
"""
import json, os, subprocess, sys

REPAIR = 'work/repair_serial.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
MANIFESTS = ('work/campaign_manifest.json',)
POWER = ('GND', '+5V', '+VLED')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def board(name):
    for mp in MANIFESTS:
        try:
            for b in json.load(open(mp, encoding='utf-8')):
                if b['pcb_name'] == name:
                    return b
        except Exception:
            pass
    # B05A-1 never made it into the campaign manifest (only 2/3/4 did), but its
    # dump and plan exist on disk; resolve them by the same naming convention.
    import glob
    dups = sorted(glob.glob('.work_b05r_route_20261202/B05/%s_*.json' % name))
    dups = [p for p in dups if not p.endswith(('.capture.json',))]
    outs = sorted(glob.glob('.work_b05r_route_20261202/out/%s_*' % name))
    if dups and outs:
        return dict(pcb_name=name, project_uuid='2a6c04d9a5634c1a9af943051daac1b3',
                    pcb=os.path.basename(dups[0])[len(name) + 1:-5],
                    dump=dups[0], outdir=outs[0])
    raise SystemExit('board not found: ' + name)


def main():
    name = sys.argv[1]
    conns = [x.strip() for x in sys.argv[2].split(',')]
    b = board(name)
    d = jl(b['dump'])
    moved = set()
    for c in d.get('components') or []:
        if str(c.get('designator', '')).upper() in conns:
            moved |= {(p.get('net') or '') for p in (c.get('pads') or [])}
    moved -= set(POWER) | {''}
    print('%s: %d nets on %s' % (name, len(moved), conns), flush=True)
    pf = os.path.join(b['outdir'], 'plan_final.json')
    plan = jl(pf)
    pmap = {e['net']: e for e in plan}
    touched = [n for n in sorted(moved) if pmap.get(n, {}).get('lines')]
    print('   of those, %d have routed copper: %s...' % (len(touched), touched[:5]), flush=True)
    reduced = [dict(e, lines=[], vias=[], failed=True) if e['net'] in touched else e
               for e in plan]
    rp = os.path.join(b['outdir'], 'plan_rip_movedconn.json')
    json.dump(reduced, open(rp, 'w', encoding='utf-8'), ensure_ascii=False)
    tp = os.path.join(b['outdir'], 'targets_movedconn.json')
    json.dump(touched, open(tp, 'w', encoding='utf-8'), ensure_ascii=False)
    out = os.path.join(b['outdir'], 'plan_fix_movedconn.json')
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([sys.executable, '-u', REPAIR, b['dump'], rp, out, tp,
                        # These nets are re-routed wholesale on a dense board, so
                        # the true-rule tightening used for single-net touch-ups
                        # (K63) would seal every 50-mil gap between connector pads
                        # and only produce long failed searches.  Normal inflation
                        # first; verify_plan catches anything that still grazes.
                        '--pad-inflate', '10', '--via-trk-inflate', '22',
                        '--track-inflate', '10.5', '--via-inflate', '30',
                        '--limit', '8000000'],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=8 * 3600)
    log = os.path.join(b['outdir'], 'fix_movedconn.log')
    open(log, 'w', encoding='utf-8').write((r.stdout or '') + (r.stderr or ''))
    print((r.stdout or '')[-600:], flush=True)
    if not os.path.exists(out):
        print('   nothing routed -> keeping the old plan', flush=True)
        return 1
    fixed = {e['net']: e for e in jl(out)}
    merged = []
    for e in plan:
        if e['net'] in fixed and e['net'] in touched:
            f = fixed[e['net']]
            merged.append({'net': e['net'], 'width': e.get('width', 6.0),
                           'lines': f['lines'], 'vias': f.get('vias') or [],
                           'failed': False})
        else:
            merged.append(e)
    mp = os.path.join(b['outdir'], 'plan_merged_movedconn.json')
    json.dump(merged, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
    subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', mp,
                    '--out', mp + '.verify.json'], capture_output=True, timeout=7200)
    v = jl(mp + '.verify.json')
    errs = v.get('errors') or []
    print('   merged plan: %d segs, %d clearance errors, %d failed nets'
          % (v.get('total_segments') or 0, len(errs), len(v.get('failed') or [])), flush=True)
    for e in errs[:6]:
        print('     ', str(e)[:130], flush=True)
    # the one-net apply only needs the nets we changed
    one = os.path.join(b['outdir'], 'plan_movedconn_only.json')
    json.dump([e for e in merged if e['net'] in touched], open(one, 'w', encoding='utf-8'),
              ensure_ascii=False)
    print('   wrote %s (%d nets)' % (one, len(touched)), flush=True)
    return 0 if not errs else 1


if __name__ == '__main__':
    sys.exit(main())
