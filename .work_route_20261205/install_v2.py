# -*- coding: utf-8 -*-
"""把 v2_local 的返修计划装进 out/（apply_all 唯一读取的目录），四道闸门。

闸门（任一条不过就跳过，绝不硬装）：
  G1 网络集合与基线完全一致（不丢网、不多网）
  G2 离线复算 verify_plan 的 errors == 0
  G3 v2 的 failed 严格少于基线
  G4 每段线段端点都在板框内（0..3937.008 / 0..3228.346，含 60mil 余量）

装之前把旧的 out/<board>/ 备份成 out_bak_<ts>/<board>/。

usage:
  install_v2.py [--dry] [--min-gain 1] [board ...]
"""
import json
import os
import shutil
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BASE = ROOT + '/.work_route_20261205/out'
V2 = ROOT + '/.work_route_20261205/v2_local'
RES = V2 + '/results.json'
TS = time.strftime('%Y%m%d_%H%M%S')
BAKD = ROOT + '/.work_route_20261205/out_bak_' + TS
W, H = 3937.008, 3228.346
POWER = {'GND', '+5V', '+VLED', ''}


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def nfailed(plan):
    return sum(1 for e in plan if e.get('failed'))


def segs_vias(plan):
    ns = nv = 0
    for e in plan:
        for ln in (e.get('lines') or []):
            ns += 1
        for _ in (e.get('vias') or []):
            nv += 1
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


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    only = [x for x in a if not x.startswith('--')]
    res = json.load(open(RES, encoding='utf-8')) if os.path.exists(RES) else {}
    # results.json 有并发覆盖的历史问题，复算结论以 verify_verdicts.json 为准
    vv = V2 + '/verify_verdicts.json'
    if os.path.exists(vv):
        try:
            v2v_ = json.load(open(vv, encoding='utf-8'))
            for k, v in v2v_.items():
                if isinstance(v, dict) and v.get('errors') is not None:
                    res.setdefault(k, {})['errors'] = v['errors']
        except Exception as e:
            print('!! 读 verify_verdicts.json 失败 %s' % e)
    rows = []
    for f in sorted(os.listdir(V2)):
        if not f.endswith('.json') or f.endswith('.rep.json') or f == 'results.json':
            continue
        b = f[:-5]
        if only and b not in only:
            continue
        v2p = os.path.join(V2, f)
        bp = os.path.join(BASE, b, 'plan_final.json')
        if not os.path.exists(bp):
            rows.append((b, 'NO_BASE', None, None, None))
            continue
        try:
            v2 = jl(v2p)
            bl = jl(bp)
        except Exception as e:
            rows.append((b, 'BAD_JSON:%s' % e, None, None, None))
            continue
        n2, n0 = nfailed(v2), nfailed(bl)
        s2, v2v = segs_vias(v2)
        sets_ok = ({e['net'] for e in v2 if e.get('net')} ==
                   {e['net'] for e in bl if e.get('net')})
        err = (res.get(b) or {}).get('errors')
        badpts = in_board(v2)
        why = []
        if not sets_ok:
            why.append('G1网络集合不一致')
        if err is None:
            why.append('G2未复算')
        elif err != 0:
            why.append('G2errors=%s' % err)
        if not (n2 < n0):
            why.append('G3无提升(%s>=%s)' % (n2, n0))
        if badpts:
            why.append('G4出界段%s' % badpts)
        rows.append((b, 'PASS' if not why else '|'.join(why), n0, n2, (s2, v2v)))
        if why or dry:
            continue
        od = os.path.join(BASE, b)
        bk = os.path.join(BAKD, b)
        os.makedirs(BAKD, exist_ok=True)
        if not os.path.exists(bk):
            shutil.copytree(od, bk)
        # 旧 apply 结论必须清掉，否则 --skip-done 会跳过；K86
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
        failed_nets = [e['net'] for e in v2 if e.get('failed')]
        old.update({'failed': n2, 'errors': 0, 'segs': s2, 'vias': v2v,
                    'failed_nets': failed_nets, 'error_list': [],
                    'nets': len([e for e in v2 if e.get('net')]),
                    'source': 'v2_local(VPI=20)', 'installed': TS})
        json.dump(old, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    print('%-22s %-28s %6s %6s %s' % ('板', '闸门', '装前', '装后', '段/孔'))
    np_ = 0
    sum0 = sum2 = 0
    for b, st, n0, n2, sv in rows:
        print('%-22s %-28s %6s %6s %s' % (b, st, n0, n2, sv or ''))
        if st == 'PASS':
            np_ += 1
            sum0 += n0
            sum2 += n2
    print('\n可安装 %d 块；这些板 failed 合计 %d -> %d' % (np_, sum0, sum2))
    print('备份目录 %s' % BAKD if os.path.exists(BAKD) else '(dry，无备份)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
