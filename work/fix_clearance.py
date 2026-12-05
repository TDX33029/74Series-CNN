#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clear residual clearance errors by ripping and re-routing just the guilty nets.

repair_serial only routes nets that are still missing from a plan, so a net that
is routed but too close to a pad/via is never touched.  Here the offending nets
are removed from the plan first, then re-routed one at a time against the rest
of the copper with the inflations tightened toward the true rule, and finally
merged back into the full plan (repair_serial's own output drops every other
net that has no lines).

usage: fix_clearance.py [--boards a,b] [--timeout N]
"""
import json, os, subprocess, sys

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
REPAIR = 'work/repair_serial.py'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verify(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=7200)
    return jl(out)


def attempt(b, pf, nets, tag, pad, trk, vt):
    plan = jl(pf)
    drop = {e['net'] for e in plan if e['net'] in nets}
    if not drop:
        print(f'  [{tag}] target nets not in plan', flush=True)
        return None
    reduced = [dict(e, lines=[], vias=[], failed=True) if e['net'] in drop else e
               for e in plan]
    rp = os.path.join(b['outdir'], f'plan_rip_{tag}.json')
    json.dump(reduced, open(rp, 'w', encoding='utf-8'), ensure_ascii=False)
    tp = os.path.join(b['outdir'], f'targets_{tag}.json')
    json.dump(sorted(drop), open(tp, 'w', encoding='utf-8'), ensure_ascii=False)
    out = os.path.join(b['outdir'], f'plan_fix_{tag}.json')
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([sys.executable, '-u', REPAIR, b['dump'], rp, out, tp,
                        '--pad-inflate', str(pad), '--via-trk-inflate', str(vt),
                        '--track-inflate', str(trk), '--via-inflate', '30',
                        '--limit', '8000000'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    open(os.path.join(b['outdir'], f'fix_{tag}.log'), 'w', encoding='utf-8').write(
        (r.stdout or '') + (r.stderr or ''))
    if not os.path.exists(out):
        print(f'  [{tag}] nothing routed', flush=True)
        return None
    fixed = {e['net']: e for e in jl(out)}
    merged = []
    for e in plan:
        if e['net'] in drop and e['net'] in fixed:
            f = fixed[e['net']]
            # 只有重布真的产出了铜才替换。旧代码在这里不判空：rip 掉的网若重布
            # 失败（repair_serial 输出里该网 lines=[] / failed=True），会被写成
            # 「lines 为空、failed False」——于是**旧的铜被原样留在下一个 merged
            # 分支里当没动过**，而「原计划里同组的另一条网」已经按新位置重布，
            # 两条同组网就重叠了。实测 B08A_FC1_b6 tight 档 6→8 个错误，
            # 多出来的正是 `DATA3/DATA1: track-track clearance -6.000`（完全重合）。
            if f.get('lines'):
                merged.append({'net': e['net'], 'width': 6.0, 'lines': f['lines'],
                               'vias': f.get('vias') or [], 'failed': False})
            else:
                merged.append(e)
        else:
            merged.append(e)
    mp = os.path.join(b['outdir'], f'plan_merged_{tag}.json')
    json.dump(merged, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
    v = verify(b['dump'], mp, mp + '.verify.json')
    return len(v.get('errors') or []), len(v.get('failed') or []), mp


def main():
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    # B04R plans live in their own manifest; without this the B04R boards that
    # carry residual clearance errors can never be repaired.
    if '--manifest' in sys.argv:
        for mp in sys.argv[sys.argv.index('--manifest') + 1].split(','):
            man += json.load(open(mp, encoding='utf-8'))
    variants = [('tight', 12, 10.6, 21.5), ('loose', 10, 10.5, 22.0)]
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        if name == 'B05A-2_POOL1_PCB':
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        if not os.path.exists(pf):
            continue
        v = verify(b['dump'], pf, pf + '.verify.json')
        errs = v.get('errors') or []
        if not errs:
            continue
        nets = []
        for e in errs:
            n = e.split(':')[0].strip()
            if n and n not in nets:
                nets.append(n)
        print(f'{name}: {len(errs)} errors, nets {nets}', flush=True)
        best = None
        for tag, pad, trk, vt in variants:
            got = attempt(b, pf, nets, tag, pad, trk, vt)
            if not got:
                continue
            e2, f2, mp = got
            print(f'  [{tag}] errors -> {e2}, failed {f2}', flush=True)
            if e2 < len(errs) and (best is None or e2 < best[0]):
                best = (e2, f2, mp)
            if e2 == 0:
                break
        if best:
            import shutil
            shutil.copy2(pf, pf + '.bak_fixclr')
            shutil.copy2(best[2], pf)
            shutil.copy2(best[2] + '.verify.json', pf + '.verify.json')
            print(f'  accepted (errors {best[0]})', flush=True)


if __name__ == '__main__':
    main()
