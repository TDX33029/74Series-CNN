#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只做「读回 + DRC」，不重写铜 —— 给「已写入但读数失败」的板收尾。

背景（2026-12-05 实测）：plan-apply 分块全部成功之后，收尾的
`pcb track-list` / `pcb drc` 常遇到 `connector did not respond`，
apply_plan 于是把 tracks/vias/drc 写成错误串，整块被判 CHECK。
重写整块要 10 分钟，而其实只需要重新读数。

做法：save → doc reload → track-list / via-list / pcb drc，把结果并进
现有的 apply_apply_summary.json（保留 nets/chunks/failed_nets）。

usage: verify_board.py <board> [<board> ...]
"""
import collections
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def cli(args, timeout=1200):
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


def counts(txt, key):
    d = jl(txt) or {}
    r = d.get('result') or {}
    if isinstance(r, dict) and 'count' in r:
        return r['count']
    return None


def drc_summary(txt):
    d = jl(txt) or {}
    c = collections.Counter()
    nets = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                c[n['errorType']] += 1
                if n['errorType'] == 'Connection Error':
                    nets[n.get('net')] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return dict(c), dict(nets)


def one(b):
    od = os.path.join(OUT1, b)
    sp = os.path.join(od, 'apply_apply_summary.json')
    rec = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
    if not isinstance(rec, dict):
        rec = {}
    # 计划里的线段/过孔数：写板实测 tracks ≈ plansegs、vias 完全相等，
    # 用它们判断「铜是否真的全落上去了」，不能只看 DRC 是不是 0。
    pf = os.path.join(od, 'plan_final.json')
    plan = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else []
    plan_segs = sum(len(e.get('lines') or []) for e in plan)
    plan_vias = sum(len(e.get('vias') or []) for e in plan)
    g, no = b.rsplit('_b', 1)
    proj, doc = G.proj_of(g), G.docs(g)[int(no)]['pcb']
    G.ensure_project(proj)
    win = 'auto'
    base = ['--project', proj, '--window', win, '--doc', doc]
    for tag, args in (('save', ['pcb', 'save']), ('reload', ['doc', 'reload'])):
        rc, txt = cli(args + base, 900)
        log('  %s rc=%d' % (tag, rc))
        if rc != 0 and tag == 'reload':
            G.recover('verify readback reload failed')
    rc_t, t_t = cli(['pcb', 'track-list'] + base, 900)
    rc_v, t_v = cli(['pcb', 'via-list'] + base, 900)
    rc_d, t_d = cli(['pcb', 'drc'] + base, 3000)
    open(os.path.join(od, 'verify_tracks.txt'), 'w', encoding='utf-8').write(t_t)
    open(os.path.join(od, 'verify_drc.json'), 'w', encoding='utf-8').write(t_d)
    tr, vi = counts(t_t, 'tracks'), counts(t_v, 'vias')
    drc, nets = drc_summary(t_d)
    rec['tracks'], rec['vias'], rec['drc'], rec['drc_nets'] = tr, vi, drc, nets
    rec['readback_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
    if tr is None:
        rec['readback_error'] = t_t[-300:]
    json.dump(rec, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sig = [n for n in nets if n and n not in G.POWER]
    clear = drc.get('Clearance Error', 0)
    enough = True
    if isinstance(tr, int) and plan_segs:
        enough = tr >= plan_segs * 0.95 and abs(vi - plan_vias) <= max(3, plan_vias // 20)
    ok = isinstance(tr, int) and clear == 0 and not sig and enough
    rec['plan_segs'], rec['plan_vias'] = plan_segs, plan_vias
    json.dump(rec, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('%-18s tracks=%s/%d vias=%s/%d drc=%s 未连信号网=%d %s'
        % (b, tr, plan_segs, vi, plan_vias, drc or '-', len(sig),
           'PASS' if ok else ('SHORT' if not enough else 'CHECK')))
    return ok


def main():
    boards = [a for a in sys.argv[1:] if not a.startswith('-')]
    if not boards:
        print(__doc__)
        return 2
    good = sum(1 for b in boards if one(b))
    log('VERIFYDONE %d/%d' % (good, len(boards)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
