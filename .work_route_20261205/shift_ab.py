# -*- coding: utf-8 -*-
"""IC 块上移 A/B（VPI=20 前提下）。

用户 2026-12-06 授权：可为失败数大的板重新布局**除 60p / 64p 排针以外**的器件。
K65 记录的结构性问题：第一排 IC bbox.minY=444，底部连接器本体上缘 431 ⇒
只剩 13 mil 净空，51~99 个连接器网无横向逃逸通道。

本脚本做法：把正面 IC 的 y 全部 +SHIFT（只改 dump，不动 EDA、不动连接器），
在同一 seed、同一 VPI=20 下与原位置对比。
"""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
R = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/router_neg18.py')
CO = os.path.join(ROOT, '.work_route_20261205/cloud_out')
LO = os.path.join(ROOT, '.work_route_20261205/out')
DUMP = os.path.join(ROOT, '.work_route_20261205/dumps')
SHIFT_D = os.path.join(ROOT, '.work_route_20261205/dumps_shift')
OUTD = os.path.join(ROOT, '.work_route_20261205/shift_ab_out')
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')
TMP = os.environ.get('TEMP', '/tmp')
SHIFT = float(os.environ.get('SHIFT_MIL', '300'))
for d in (SHIFT_D, OUTD):
    os.makedirs(d, exist_ok=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def best_seed(b):
    c = []
    for base in (CO, LO):
        p = os.path.join(base, b, 'plan_final.json')
        if os.path.exists(p):
            try:
                c.append((sum(1 for e in jl(p) if e.get('failed')), p))
            except Exception:
                pass
    return sorted(c)[0][1] if c else None


def is_conn(ref):
    r = ref[1:] if ref.startswith('J') else ''
    return ref.startswith('J') and r.isdigit()


def make_shift_dump(b):
    """只上移正面 IC（layer==1、kind==IC、非 J*），连接器/LED/背面件一律不动。"""
    g, no = b.rsplit('_b', 1)
    lf = os.path.join(AUTH, '%s_pcb_b%s.json' % (g, no))
    dp = os.path.join(DUMP, b + '.json')
    if not os.path.exists(lf):
        return None, '缺布局文件'
    lay = json.load(open(lf, encoding='utf-8'))
    ics = {p['ref'] for p in lay.get('parts') or []
           if p.get('kind') == 'IC' and p.get('layer') == 1 and not is_conn(p.get('ref') or '')}
    if not ics:
        return None, '布局里没有 IC'
    d = json.load(open(dp, encoding='utf-8'))
    hit = 0
    for c in d['components']:
        if c.get('designator') not in ics:
            continue
        hit += 1
        c['y'] = round(float(c.get('y') or 0) + SHIFT, 3)
        bb = c.get('bbox') or {}
        if bb:
            bb['minY'] = round(float(bb.get('minY') or 0) + SHIFT, 3)
            bb['maxY'] = round(float(bb.get('maxY') or 0) + SHIFT, 3)
        for q in c.get('pads') or []:
            q['y'] = round(float(q.get('y') or 0) + SHIFT, 3)
    if not hit:
        return None, 'dump 与布局 IC 名对不上'
    out = os.path.join(SHIFT_D, b + '.json')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    return out, '%d IC +%g' % (hit, SHIFT)


def route(b, model, seed, only, tag, budget):
    op = os.path.join(OUTD, '%s.%s.json' % (b, tag))
    rp = os.path.join(OUTD, '%s.%s.rep.json' % (b, tag))
    for f in (op, rp):
        if os.path.exists(f):
            os.remove(f)
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
               ROUTE_VIA_PAD_INFLATE='20')
    cmd = [sys.executable, R, '--model', model, '--out', op, '--report', rp,
           '--iters', '8', '--time', str(budget), '--rip-max', '24']
    if seed:
        cmd += ['--seed', seed]
    if only:
        cmd += ['--only', only]
    t0 = time.time()
    try:
        subprocess.run(cmd, capture_output=True, env=env, timeout=budget * 2 + 900)
    except subprocess.TimeoutExpired:
        return '超时', int(time.time() - t0)
    if not os.path.exists(op):
        return '无产物', int(time.time() - t0)
    nf = sum(1 for e in jl(op) if e.get('failed'))
    return nf, int(time.time() - t0)


def work(b):
    seed = best_seed(b)
    if not seed:
        return (b, '无seed', '—', '—', 0)
    fails = [e['net'] for e in jl(seed) if e.get('failed')]
    n0 = len(fails)
    if n0 == 0:
        return (b, 0, 0, 0, 0)
    tp = os.path.join(TMP, 'ab_%s.json' % b)
    json.dump(fails, open(tp, 'w'), ensure_ascii=False)
    d_shift, info = make_shift_dump(b)
    orig = os.path.join(DUMP, b + '.json')
    n_orig, t1 = route(b, orig, seed, tp, 'orig', 1200)
    if d_shift:
        n_sh, t2 = route(b, d_shift, seed, tp, 'shift', 1200)
    else:
        n_sh, t2 = info, 0
    return (b, n0, n_orig, n_sh, t1 + t2)


BOARDS = ['B09A_FC2_b9', 'B08A_FC1_b9', 'B08A_FC1_b2', 'B05A_POOL1_b4',
          'B06A_CONV2_b9', 'B07A_POOL2_b2']
if __name__ == '__main__':
    bs = sys.argv[1:] or BOARDS
    print('板                    起始  VPI20原位  VPI20+上移%g  用时s' % SHIFT, flush=True)
    with ThreadPoolExecutor(max_workers=int(os.environ.get('NPROC', '6'))) as ex:
        for r in ex.map(work, bs):
            print('%-20s %5s %9s %11s %7s' % r, flush=True)
