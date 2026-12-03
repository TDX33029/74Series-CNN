#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Route only the reworked nets of one board against its existing copper.

usage: phase_c_route.py <spec.json> [--time 2400]
Uses <outdir>/c_dump.json as the model and <outdir>/c_seed.json as the fixed
copper; routes only <outdir>/c_targets.json. Writes c_plan_delta.json.
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    tsec = '2400'
    if '--time' in sys.argv:
        tsec = sys.argv[sys.argv.index('--time') + 1]
    name = spec['name']
    outdir = os.path.join(BASE, 'out', name)
    dump = os.path.join(outdir, 'c_dump.json')
    seed = os.path.join(outdir, 'c_seed.json')
    only = os.path.join(outdir, 'c_targets.json')
    out = os.path.join(outdir, 'c_plan_raw.json')
    rep = os.path.join(outdir, 'c_report.json')
    env = dict(ENV,
               ROUTE_W='2.0', ROUTE_PASS0_EXPAND='250000',
               ROUTE_PASS0_MID='1000000', ROUTE_PASS0_FULL='8000000',
               ROUTE_ORDER='short', ROUTE_ITER_EXPAND='1500000,4000000,8000000',
               ROUTE_PAD_INFLATE='14', ROUTE_MAX_EXPAND='8000000')
    cmd = [sys.executable, '-u', ROUTER, '--model', dump, '--out', out, '--report', rep,
           '--seed', seed, '--only', only, '--iters', '4', '--rip-max', '6', '--time', tsec]
    print('=== route', name, flush=True)
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding='utf-8', errors='replace', env=env, bufsize=1)
    for line in p.stdout:
        sys.stdout.write('  | ' + line)
        sys.stdout.flush()
    p.wait()
    print(f'  router rc={p.returncode} {time.time()-t0:.0f}s', flush=True)
    if not os.path.exists(out):
        print('  FAIL no plan', flush=True)
        return 1
    norm = os.path.join(outdir, 'c_plan_norm.json')
    subprocess.run([sys.executable, NORM, out, norm], check=False, env=ENV)
    vout = os.path.join(outdir, 'c_verify.json')
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', norm, '--out', vout],
                   check=False, env=ENV, capture_output=True, text=True)
    v = jl(vout)
    print(f'  verify errors={len(v["errors"])} failed={len(v.get("failed") or [])}', flush=True)
    for e in v['errors'][:6]:
        print('    ', e, flush=True)

    targets = set(json.load(open(only, encoding='utf-8')))
    plan = json.load(open(norm, encoding='utf-8'))
    delta = [e for e in plan if e['net'] in targets
             and not e.get('failed') and e.get('lines')]
    dl = sum(len(e['lines']) for e in delta)
    dv = sum(len(e.get('vias') or []) for e in delta)
    json.dump(delta, open(os.path.join(outdir, 'c_plan_delta.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    failed = [n for n in targets if not any(e['net'] == n and e.get('lines') for e in plan)]
    print(f'  delta nets={len(delta)} lines={dl} vias={dv} still_failed={len(failed)}',
          flush=True)
    if failed:
        print('   failed:', failed[:10], flush=True)
    # only clearance errors inside the target nets block the write
    tgt_err = [e for e in v['errors']
               if any(e.startswith(n + ':') for n in targets)]
    print(f'  target-net clearance errors={len(tgt_err)}', flush=True)
    json.dump({'nets': len(delta), 'lines': dl, 'vias': dv, 'failed': failed,
               'errors_total': len(v['errors']), 'errors_target': tgt_err[:20]},
              open(os.path.join(outdir, 'c_route_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0 if not tgt_err else 2


if __name__ == '__main__':
    sys.exit(main())
