#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Route one board offline: negotiate, verify, targeted-repair loop.

usage: route_board.py <dump.json> <outdir> [--step 10] [--time 1800] [--rounds 3]
Writes <outdir>/plan_final.json + plan_final_verify.json + route_summary.json
"""
import argparse, json, math, os, re, subprocess, sys, time

ROUTER = os.environ.get('ROUTER_SCRIPT', 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/backplane_route/lib/router_neg18.py')
VERIFY = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/backplane_route/lib/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'


def run(cmd, env_extra=None, timeout=7200, stream=False):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    if env_extra:
        env.update(env_extra)
    t0 = time.time()
    if stream:
        # keep the router's progress lines visible in the scheduler log
        buf = []
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding='utf-8', errors='replace', env=env,
                             bufsize=1)
        try:
            for line in p.stdout:
                buf.append(line)
                sys.stdout.write('    | ' + line)
                sys.stdout.flush()
            p.wait(timeout=max(1, timeout - (time.time() - t0)))
        except subprocess.TimeoutExpired:
            p.kill()
            buf.append('TIMEOUT')
            return 124, ''.join(buf), time.time() - t0
        return p.returncode, ''.join(buf), time.time() - t0
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=env, timeout=timeout)
        return r.returncode, r.stdout + r.stderr, time.time() - t0
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or '') + 'TIMEOUT', time.time() - t0


SOFT = ('degree bend',)      # F3 允许水平/垂直走线：90° 拐角是外观项，不是 DRC 违规


def hard_errors(errs):
    return [e for e in errs if not any(k in e for k in SOFT)]


def verify(dump, plan, out):
    rc, so, dt = run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out])
    try:
        d = json.load(open(out, encoding='utf-8'))
    except Exception:
        return 999, [], [], f'verify failed: {so[-200:]}'
    errs = d['errors']
    hard = hard_errors(errs)
    nb = len(errs) - len(hard)
    note = ('（另有 %d 处 90° 拐角，按 F3 不计）' % nb) if nb else ''
    return len(hard), hard, d.get('failed', []), note


def bad_nets(errors):
    nets = set()
    for e in errors:
        if any(k in e for k in SOFT):
            continue
        head = e.split(':')[0].strip()
        if '//B04_' in head:
            a, c = head.split('//B04_', 1)
            nets.add(a)
            nets.add('/B04_' + c)
        elif head:
            # every verify error starts with the offending net name; track-pad
            # errors used to be dropped here (no '/' in the name) so the repair
            # rounds for those nets never ran.
            nets.add(head.split('/ ')[0].strip())
    return nets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dump')
    ap.add_argument('outdir')
    ap.add_argument('--step', default='10')
    ap.add_argument('--time', type=int, default=1200)
    ap.add_argument('--rounds', type=int, default=5)
    ap.add_argument('--first', default='', help='JSON list of nets to give top priority in pass0')
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    dump = os.path.abspath(args.dump)
    log = lambda s: print(s, flush=True)
    summary = {'dump': dump, 'rounds': []}
    best = None   # (score, plan_path, verify_path)
    plan_path = None

    def rout(model_dump, out, report, seed=None, only=None, iters=8, tsec=None, rip_max=None,
             first=None):
    # cap the A* expansion so an impossible edge fails in seconds, not minutes
        cmd = [sys.executable, ROUTER, '--model', model_dump, '--out', out,
               '--report', report, '--iters', str(iters),
               '--time', str(tsec or args.time)]
        if seed:
            cmd += ['--seed', seed]
        if first:
            cmd += ['--first', first]
        if only:
            op = os.path.join(args.outdir, 'only.json')
            json.dump(sorted(only), open(op, 'w'))
            cmd += ['--only', op]
        if rip_max:
            cmd += ['--rip-max', str(rip_max)]
        return run(cmd, {'ROUTE_STEP': args.step, 'ROUTE_MAX_EXPAND': os.environ.get('ROUTE_MAX_EXPAND', '8000000')},
                   timeout=(tsec or args.time) + 1800, stream=True)

    # pass 1: full negotiation
    p1 = os.path.join(args.outdir, 'plan_r1.json')
    rc, so, dt = rout(dump, p1, os.path.join(args.outdir, 'rep_r1.json'),
                      first=(args.first or None))
    log(f'[r1] rc={rc} {dt:.0f}s ' + (so.strip().splitlines() or [''])[-1])
    if not os.path.exists(p1):
        # a single pass0 can outrun the wall clock; retry with a short budget so
        # the router emits a partial plan that the repair rounds can build on
        short = max(300, args.time // 4)
        log(f'[r1b] retry with {short}s budget')
        rc, so, dt = rout(dump, p1, os.path.join(args.outdir, 'rep_r1b.json'),
                          iters=4, tsec=short)
    if not os.path.exists(p1):
        summary['error'] = 'router failed: ' + so[-300:]
        json.dump(summary, open(os.path.join(args.outdir, 'route_summary.json'), 'w'))
        return 2
    norm = os.path.join(args.outdir, 'plan_n1.json')
    run([sys.executable, NORM, p1, norm])
    n, errs, failed, msg = verify(dump, norm, os.path.join(args.outdir, 'ver_n1.json'))
    log(f'[r1] verify errors={n} failed={len(failed)} {msg}')
    # a clearance-free plan with a couple of unrouted nets is far more useful
    # than a plan with one clearance error: only errors block the EDA write.
    # 与迭代里的评分口径一致：(未布通网数, 间距错误数) —— 越小越好
    best = ((len(failed), n), norm, os.path.join(args.outdir, 'ver_n1.json'))
    plan_path = norm

    for rnd in range(args.rounds):
        if best[0] == (0, 0):
            break
        # which nets to re-route
        pend = set(failed)
        pend |= bad_nets(errs)
        if not pend:
            break
        plan = json.load(open(plan_path, encoding='utf-8'))
        seed = [dict(e, lines=[], vias=[], failed=True) if e['net'] in pend else e
                for e in plan]
        sp = os.path.join(args.outdir, f'seed_r{rnd}.json')
        json.dump(seed, open(sp, 'w'), ensure_ascii=False)
        out = os.path.join(args.outdir, f'plan_r{rnd + 2}.json')
        # K63: raster rounding eats ~2-3 mil of every keep-out, so a repair
        # round must use the tightened inflations or EDA will still report
        # 1.3-5.4 mil track-track / track-pad / via-track errors.
        os.environ['ROUTE_PAD_INFLATE'] = '12'
        os.environ['ROUTE_TRACK_INFLATE'] = '14.5'
        os.environ['ROUTE_VIA_TRK_INFLATE'] = '23'
        os.environ['ROUTE_ORDER'] = 'short'
        # no --only here: with a seed the pending set is already exactly the
        # failed nets, while --only would ALSO forbid ripping the neighbours
        # that seal a pad -- that restriction is why B07A-1/B09A-12 repairs
        # never opened the blocked escapes.
        rc, so, dt = rout(dump, out, os.path.join(args.outdir, f'rep_r{rnd + 2}.json'),
                          # rip_max 8->16：B06A_b2 有 29 个失败网同时挤同一条
                          # 底部逃生缝，每轮只 rip 8 个邻居换不出空间（K97）。
                          seed=sp, only=None, iters=4, rip_max=16,
                          tsec=min(1800, args.time))
        for _k in ('ROUTE_PAD_INFLATE', 'ROUTE_TRACK_INFLATE', 'ROUTE_VIA_TRK_INFLATE',
                   'ROUTE_ORDER'):
            os.environ.pop(_k, None)
        log(f'[r{rnd+2}] reroute {len(pend)} nets rc={rc} {dt:.0f}s ' +
            (so.strip().splitlines() or [''])[-1])
        if not os.path.exists(out):
            continue
        npath = os.path.join(args.outdir, f'plan_n{rnd + 2}.json')
        run([sys.executable, NORM, out, npath])
        vpath = os.path.join(args.outdir, f'ver_n{rnd+2}.json')
        n2, errs, failed, msg = verify(dump, npath, vpath)
        log(f'[r{rnd+2}] verify errors={n2} failed={len(failed)}')
        # 评分不能只看 `10*errors+failed`：B08A_FC1_b6 第 4 轮做到
        # failed=0 / errors=6，而第 3 轮是 failed=14 / errors=0，
        # 旧评分 (60 vs 140) 会**选 14 个网没布的那个**（K92）。
        # 功能优先：先比「未布通网数」，未布数相同才比间距错误。
        score = (len(failed), n2)
        summary['rounds'].append({'net_reroute': len(pend), 'errors': n2,
                                  'failed': len(failed), 'score': list(score)})
        if score < best[0]:
            best = (score, npath, vpath)
        plan_path = npath       # keep the latest as seed for next round
    final_plan = os.path.join(args.outdir, 'plan_final.json')
    json.dump(json.load(open(best[1], encoding='utf-8')),
              open(final_plan, 'w'), ensure_ascii=False)
    v = json.load(open(best[2], encoding='utf-8'))
    summary.update(errors=len(v['errors']), failed=len(v.get('failed', [])),
                   nets=v.get('routed_nets'), segs=sum(len(e['lines']) for e in
                   json.load(open(final_plan, encoding='utf-8'))),
                   vias=sum(len(e.get('vias') or []) for e in
                   json.load(open(final_plan, encoding='utf-8'))))
    # also record the remaining failures for the report
    summary['failed_nets'] = v.get('failed', [])
    summary['error_list'] = v['errors'][:20]
    json.dump(summary, open(os.path.join(args.outdir, 'route_summary.json'), 'w'),
              ensure_ascii=False, indent=1)
    log(json.dumps({k: summary[k] for k in ('errors', 'failed', 'nets', 'segs', 'vias')}))
    return 0 if not v['errors'] and not v.get('failed') else 1


if __name__ == '__main__':
    sys.exit(main())
