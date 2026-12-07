# -*- coding: utf-8 -*-
"""把云端 out_v2 的计划装进 out/（四道闸门与 install_v2 相同，独立复算）。

云端作业 130312982(b4/b5) 在 6 个节点上跑完 36 块板，产出 out_v2/<board>/plan_final.json。
本地只有 4 块比云端差（B06A_b2 14→7、B08A_b3 12→9、B08A_b1 1→0、B08A_b12 1→0），
本脚本只对这些板做安装；每块必须先本地 verify_plan 复算 errors==0 才许装（E5）。

usage:
  install_cloud_v2.py [--dry] [--min-gain 1] [board ...]
"""
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BASE = ROOT + '/.work_route_20261205/out'
CL = ROOT + '/.work_route_20261205/cloud_v3/out_v3'
DUMP = ROOT + '/.work_route_20261205/dumps'
VERIFY = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
TS = time.strftime('%Y%m%d_%H%M%S')
BAKD = ROOT + '/.work_route_20261205/out_bak_' + TS
TMP = os.path.join(os.environ.get('TEMP', '/tmp'), 'clv2')
W, H = 3937.008, 3228.346


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def nfailed(plan):
    return sum(1 for e in plan if e.get('failed'))


def segs_vias(plan):
    ns = nv = 0
    for e in plan:
        ns += len(e.get('lines') or [])
        nv += len(e.get('vias') or [])
    return ns, nv


def in_board(plan):
    bad = 0
    for e in plan:
        for ln in (e.get('lines') or []):
            for pt in (ln.get('points') or []):
                x, y = float(pt[0]), float(pt[1])
                if not (-1 <= x <= W + 1 and -1 <= y <= H + 1):
                    bad += 1
    return bad


def verify(b):
    """离线独立复算（真实规则），返回 errors 个数或 None。"""
    os.makedirs(TMP, exist_ok=True)
    rp = os.path.join(TMP, b + '.verdict.json')
    if os.path.exists(rp):
        os.remove(rp)
    try:
        subprocess.run([sys.executable, VERIFY,
                        '--dump', os.path.join(DUMP, b + '.json'),
                        '--plan', os.path.join(CL, b, 'plan_final.json'),
                        '--out', rp],
                       capture_output=True, timeout=3000,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    except subprocess.TimeoutExpired:
        return None
    if not os.path.exists(rp):
        return None
    try:
        return len(jl(rp).get('errors') or [])
    except Exception:
        return None


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    gainmin = 1
    if '--min-gain' in a:
        gainmin = int(a[a.index('--min-gain') + 1])
    only = [x for x in a if not x.startswith('--') and not x.isdigit()]
    cands = []
    for b in sorted(os.listdir(CL)):
        if only and b not in only:
            continue
        vp = os.path.join(CL, b, 'plan_final.json')
        bp = os.path.join(BASE, b, 'plan_final.json')
        if not os.path.exists(vp):
            continue
        # b4/b5 目前没有任何计划（从未写过板），以「无基线」处理：只要离线复算
        # errors==0 就允许安装，不能因为没有旧计划而跳过。
        has_base = os.path.exists(bp)
        try:
            n2 = nfailed(jl(vp))
            n0 = nfailed(jl(bp)) if has_base else 10 ** 6
        except Exception:
            continue
        if n0 - n2 >= gainmin:
            cands.append((b, n0, n2))
    print('候选（云端有产物）%d 块' % len(cands), flush=True)
    # 并发复算（不碰 EDA，≤4 个）
    with ThreadPoolExecutor(max_workers=4) as ex:
        errs = dict(zip([c[0] for c in cands], ex.map(lambda c: verify(c[0]), cands)))
    rows = []
    for b, n0, n2 in cands:
        v2 = jl(os.path.join(CL, b, 'plan_final.json'))
        bl = jl(os.path.join(BASE, b, 'plan_final.json'))
        sets_ok = True if not has_base else ({e['net'] for e in v2 if e.get('net')} ==
                                            {e['net'] for e in bl if e.get('net')})
        s2, v2v = segs_vias(v2)
        why = []
        if not sets_ok:
            why.append('G1网络集合不一致')
        e = errs.get(b)
        if e is None:
            why.append('G2未复算')
        elif e != 0:
            why.append('G2errors=%s' % e)
        if not (n2 < n0):
            why.append('G3无提升')
        badpts = in_board(v2)
        if badpts:
            why.append('G4出界段%s' % badpts)
        rows.append((b, 'PASS' if not why else '|'.join(why), n0, n2, (s2, v2v)))
        if why or dry:
            continue
        od = os.path.join(BASE, b)
        bk = os.path.join(BAKD, b)
        os.makedirs(BAKD, exist_ok=True)
        os.makedirs(od, exist_ok=True)
        if os.path.exists(od) and os.listdir(od) and not os.path.exists(bk):
            shutil.copytree(od, bk)
        for junk in ('apply_apply_summary.json',):
            p = os.path.join(od, junk)
            if os.path.exists(p):
                os.remove(p)
        json.dump(v2, open(os.path.join(od, 'plan_final.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
        old = {}
        sp = os.path.join(od, 'route_summary.json')
        if os.path.exists(sp):
            try:
                old = json.load(open(sp, encoding='utf-8'))
            except Exception:
                old = {}
        old.update({'failed': n2, 'errors': 0, 'segs': s2, 'vias': v2v,
                    'failed_nets': [e['net'] for e in v2 if e.get('failed')],
                    'error_list': [], 'nets': len([e for e in v2 if e.get('net')]),
                    'source': 'cloud_v2(130312982(b4/b5))', 'installed': TS})
        json.dump(old, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    print('\n%-22s %-26s %6s %6s %s' % ('板', '闸门', '装前', '装后', '段/孔'))
    s0 = s2 = 0
    for b, st, n0, n2, sv in rows:
        print('%-22s %-26s %6s %6s %s' % (b, st, n0, n2, sv or ''))
        if st == 'PASS':
            s0 += n0
            s2 += n2
    print('\n可安装合计 %d -> %d' % (s0, s2))
    if os.path.exists(BAKD):
        print('备份 %s' % BAKD)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
