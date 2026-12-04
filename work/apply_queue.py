#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serial EDA writer for the routing campaign.

For every board in the manifest whose offline plan verified with 0 errors and
that has not been applied yet, rip the board and write the plan in 15-net
chunks (work/move_block_apply.py, which holds the EDA lock itself), then record
the DRC verdict.  Never runs two EDA writes at once.

usage: apply_queue.py <manifest.json> [--dry]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
MB = os.path.join('.', 'work', 'move_block_apply.py')


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verify_errors(b, outdir):
    """Always verify plan_final.json itself.

    route_board keeps the best-scoring round, and that is not necessarily the
    highest-numbered ver_nN.json (B07A-2: ver_n3 had 3 errors while the chosen
    plan_final verifies 0).  Reading an arbitrary ver_nN would skip good plans.
    """
    vp = os.path.join(outdir, 'plan_final_verify.json')
    alt = os.path.join(outdir, 'plan_final.json.verify.json')
    pf = os.path.join(outdir, 'plan_final.json')
    # promote4/ripfix write plan_final.json.verify.json; use whichever verify
    # file is not older than the plan so the queue does not re-verify a board
    # that was already checked offline (each verify costs 5-10 minutes).
    cands = [p for p in (vp, alt) if os.path.exists(p)]
    if cands:
        best = max(cands, key=os.path.getmtime)
        if not os.path.exists(pf) or os.path.getmtime(best) >= os.path.getmtime(pf):
            try:
                return len(jl(best).get('errors') or []), os.path.basename(best)
            except Exception:
                pass
    if not os.path.exists(vp):
        subprocess.run([sys.executable, '.work_b04r_route_20261202/scripts/verify_plan.py',
                        '--dump', b['dump'], '--plan', os.path.join(outdir, 'plan_final.json'),
                        '--out', vp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    try:
        return len(jl(vp).get('errors') or []), 'plan_final_verify.json'
    except Exception:
        return None, None


def main():
    man = json.load(open(sys.argv[1], encoding='utf-8'))
    dry = '--dry' in sys.argv
    log = lambda s: print(f'[{time.strftime("%H:%M:%S")}] {s}', flush=True)
    # One EDA writer at a time is enforced by the lock inside move_block_apply;
    # ordering boards by project keeps consecutive writes inside one project so
    # the EDA never has to switch projects back and forth (user rule).
    man = sorted(man, key=lambda b: (b.get('project_uuid') or '', b['pcb_name']))
    for b in man:
        outdir = b['outdir']
        plan = os.path.join(outdir, 'plan_final.json')
        marker = os.path.join(outdir, 'applied_ok.json')
        if not os.path.exists(plan):
            continue
        if os.path.exists(marker):
            continue
        n, src = verify_errors(b, outdir)
        if n is None:
            log(f'{b["pcb_name"]}: no verify file yet, skip')
            continue
        if n > 0:
            log(f'{b["pcb_name"]}: verify errors {n} ({src}) -> NOT applied')
            json.dump({'skipped': 'verify errors', 'errors': n, 'src': src},
                      open(os.path.join(outdir, 'apply_skipped.json'), 'w'),
                      ensure_ascii=False, indent=1)
            continue
        pl = json.load(open(plan, encoding='utf-8'))
        nets = [e for e in pl if e.get('lines')]
        if not nets:
            continue
        ap = os.path.join(outdir, 'plan_apply.json')
        json.dump(nets, open(ap, 'w', encoding='utf-8'), ensure_ascii=False)
        spec = os.path.join(outdir, 'spec_apply.json')
        json.dump({'key': b['pcb_name'], 'project': b['project_uuid'],
                   'pcb': b['pcb'], 'name': b['pcb_name']},
                  open(spec, 'w', encoding='utf-8'), ensure_ascii=False)
        nomove = os.path.join(outdir, 'nomove.json')
        open(nomove, 'w').write('[]')
        log(f'{b["pcb_name"]}: applying {len(nets)} nets '
            f'({sum(len(e["lines"]) for e in nets)} lines)')
        if dry:
            continue
        sm = os.path.join(outdir, 'apply', 'mb_summary.json')
        # A stale summary from an earlier run must never be read as this run's
        # result: the EDA connector may drop mid-apply and every later board
        # would then look "applied" with the previous run's track count.
        if os.path.exists(sm):
            os.remove(sm)
        t_start = time.time()
        r = subprocess.run([sys.executable, '-u', MB, spec, nomove, '0', ap,
                            os.path.join(outdir, 'apply')],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        open(os.path.join(outdir, 'apply_queue.log'), 'w', encoding='utf-8').write(
            (r.stdout or '') + (r.stderr or ''))
        ok = False
        summary = {}
        fresh = os.path.exists(sm) and os.path.getmtime(sm) >= t_start - 2
        if r.returncode != 0:
            log(f'{b["pcb_name"]}: writer rc={r.returncode} -> NOT applied '
                f'(see apply_queue.log)')
            continue
        if fresh:
            summary = json.load(open(sm, encoding='utf-8'))
            drc = summary.get('drc') or {}
            clear = sum(v for k, v in drc.items() if 'Clearance' in k)
            ok = bool(summary.get('tracks')) and clear == 0
            log(f'{b["pcb_name"]}: rc={r.returncode} tracks={summary.get("tracks")} '
                f'vias={summary.get("vias")} drc={drc} -> {"OK" if ok else "CHECK"}')
        else:
            log(f'{b["pcb_name"]}: rc={r.returncode} no summary; see apply_queue.log')
        if ok:
            json.dump({'applied': True, 'nets': len(nets), 'tracks':
                       summary.get('tracks'), 'vias': summary.get('vias'),
                       'drc': summary.get('drc')},
                      open(marker, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
