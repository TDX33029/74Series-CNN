#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主控独立复核（E5）：不采信写板脚本的自查，自己从 EDA 现读 + 现跑 DRC。

对每块板：
  * `pcb track-list` 现读走线数，与本地 plan_final 的线段数比
  * `pcb drc` 现跑，统计 Clearance / Connection / Netlist
  * Connection Error 涉及的网必须 ⊆ {GND,+5V,+VLED} ∪ 该板 failed_nets
判据（与 AGENTS.md K54/K58 一致）：
  * Clearance Error == 0
  * 走线数 ≥ 计划线段数 × 0.95
  * 非电源 + 非失败网的 Connection Error == 0

usage: spot_check.py [--boards a,b,c] [--all] [--sample 8]
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
REP = os.path.join(ROOT, '.work_route_20261205/spot_check.json')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
# F1 层分配（AGENTS.md）
POURS_F1 = {1: 'GND', 2: '+5V', 15: 'GND', 16: '+5V', 17: 'GND', 18: '+VLED'}


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def cli(args, timeout=1800):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'


def jl(txt):
    i = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not i:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(i):])[0]
    except Exception:
        return None


def drc_counts(txt):
    d = jl(txt) or {}
    c = collections.Counter()
    nets = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                c[n['errorType']] += 1
                if n['errorType'] == 'Connection Error':
                    ex = n.get('explanation') or {}
                    ed = ex.get('errData') or {}
                    nets[ed.get('net') or (n.get('obj1') or {}).get('suffix')] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return dict(c), dict(nets)


def one(b):
    od = os.path.join(OUT1, b)
    g, no = b.rsplit('_b', 1)
    proj, doc = G.proj_of(g), G.docs(g)[int(no)]['pcb']
    G.ensure_project(proj)
    base = ['--project', proj, '--doc', doc]
    rc, tt = cli(['pcb', 'track-list'] + base)
    tr = ((jl(tt) or {}).get('result') or {}).get('count')
    # F1 铺铜核对：6 层的层/网必须精确命中
    rc, tp = cli(['pcb', 'pour-list'] + base)
    pours = {int(p.get('layer') or 0): p.get('net')
             for p in (((jl(tp) or {}).get('result') or {}).get('pours') or [])}
    pours_ok = (pours == POURS_F1)
    rc2, td = cli(['pcb', 'drc'] + base, 3600)
    drc, nets = drc_counts(td)
    pf = os.path.join(od, 'plan_final.json')
    plan = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else []
    segs = sum(len(e.get('lines') or []) for e in plan)
    failed = set()
    s = os.path.join(od, 'route_summary.json')
    if os.path.exists(s):
        failed = set(json.load(open(s, encoding='utf-8')).get('failed_nets') or [])
    sig = sorted(n for n in nets
                 if n and n not in G.POWER and n not in failed
                 and not any(n.endswith('/' + f.split('/')[-1]) for f in failed))
    clear = drc.get('Clearance Error', 0)
    enough = (isinstance(tr, int) and (not segs or tr >= segs * 0.95))
    ok = isinstance(tr, int) and clear == 0 and not sig and enough and pours_ok
    log('%-18s tracks=%s/%d pours=%d/%s 未连(非失败网)=%d %s'
        % (b, tr, segs, len(pours), 'OK' if pours_ok else 'MISMATCH',
           len(sig), 'PASS' if ok else 'FAIL'))
    if not pours_ok:
        log('   铺铜不符: got=%s want=%s' % (sorted(pours.items()),
                                            sorted(POURS_F1.items())))
    if sig:
        log('   多余未连网: %s' % sig[:8])
    return dict(board=b, tracks=tr, plan_segs=segs, drc=drc, sig=sig,
                pours=pours, pours_ok=pours_ok, ok=ok,
                at=time.strftime('%Y-%m-%d %H:%M:%S'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boards', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--sample', type=int, default=0)
    a = ap.parse_args()
    boards = [x for x in a.boards.split(',') if x]
    if a.all or a.sample:
        allb = sorted(os.path.basename(os.path.dirname(p))
                      for p in [os.path.join(OUT1, d, 'plan_final.json')
                                for d in os.listdir(OUT1)]
                      if os.path.exists(p) and '.bad_sliver' not in p)
        if a.sample:
            step = max(1, len(allb) // a.sample)
            allb = allb[::step][:a.sample]
        boards = boards or allb
    if not boards:
        print(__doc__)
        return 2
    res = [one(b) for b in boards]
    json.dump(res, open(REP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('SPOT %d 块，PASS %d' % (len(res), sum(1 for r in res if r['ok'])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
