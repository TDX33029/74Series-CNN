# -*- coding: utf-8 -*-
"""把 v6_local（整板从零重布）的产物按四道闸门装进 out/。

闸门与 install_v2 / install_cloud_v2 完全一致：
  G1 网集合与现有计划一致
  G2 离线复算 errors == 0
  G3 failed 严格少于现有
  G4 线段端点全在板框内

usage: install_v4.py [--dry] [board ...]
"""
import json
import os
import shutil
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BASE = ROOT + '/.work_route_20261205/out'
V4 = ROOT + '/.work_route_20261205/v6_local'
TS = time.strftime('%Y%m%d_%H%M%S')
BAKD = ROOT + '/.work_route_20261205/out_bak_v6_' + TS
W, H = 3937.008, 3228.346


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    only = [x for x in a if not x.startswith('--')]
    rows = []
    for f in sorted(os.listdir(V4)):
        if not f.endswith('.json') or f.endswith(('.rep.json', '.verify.json')) \
                or f in ('results.json',):
            continue
        b = f[:-5]
        if only and b not in only:
            continue
        vp = os.path.join(V4, f)
        bp = os.path.join(BASE, b, 'plan_final.json')
        if not os.path.exists(bp):
            continue
        try:
            v4 = jl(vp)
            bl = jl(bp)
        except Exception as e:
            rows.append((b, 'BAD_JSON:%s' % e, None, None))
            continue
        if not isinstance(v4, list):
            continue
        n4 = sum(1 for e in v4 if e.get('failed'))
        n0 = sum(1 for e in bl if e.get('failed'))
        vf = os.path.join(V4, b + '.verify.json')
        err = None
        if os.path.exists(vf):
            try:
                err = len(jl(vf).get('errors') or [])
            except Exception:
                err = None
        sets_ok = ({e['net'] for e in v4 if e.get('net')} ==
                   {e['net'] for e in bl if e.get('net')})
        bad = 0
        for e in v4:
            for ln in (e.get('lines') or []):
                pts = ln.get('points')
                if pts:
                    seq = [(float(p[0]), float(p[1])) for p in pts]
                elif 'X1' in ln:
                    seq = [(float(ln['X1']), float(ln['Y1'])),
                           (float(ln['X2']), float(ln['Y2']))]
                else:
                    seq = []
                for x, y in seq:
                    if not (-1 <= x <= W + 1 and -1 <= y <= H + 1):
                        bad += 1
        why = []
        if not sets_ok:
            why.append('G1网集合不一致')
        if err is None:
            why.append('G2未复算')
        elif err != 0:
            why.append('G2errors=%s' % err)
        if not (n4 < n0):
            why.append('G3无提升(%s>=%s)' % (n4, n0))
        if bad:
            why.append('G4出界%s' % bad)
        rows.append((b, 'PASS' if not why else '|'.join(why), n0, n4))
        if why or dry:
            continue
        od = os.path.join(BASE, b)
        bk = os.path.join(BAKD, b)
        os.makedirs(BAKD, exist_ok=True)
        if not os.path.exists(bk):
            shutil.copytree(od, bk)
        for junk in ('apply_apply_summary.json',):
            p = os.path.join(od, junk)
            if os.path.exists(p):
                os.remove(p)
        json.dump(v4, open(os.path.join(od, 'plan_final.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
        old = {}
        sp = os.path.join(od, 'route_summary.json')
        if os.path.exists(sp):
            try:
                old = json.load(open(sp, encoding='utf-8'))
            except Exception:
                old = {}
        old.update({'failed': n4, 'errors': 0,
                    'segs': sum(len(e.get('lines') or []) for e in v4),
                    'vias': sum(len(e.get('vias') or []) for e in v4),
                    'failed_nets': [e['net'] for e in v4 if e.get('failed')],
                    'error_list': [], 'nets': len([e for e in v4 if e.get('net')]),
                    'source': 'v6_scratch(整板从零+长网优先)', 'installed': TS})
        json.dump(old, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    print('%-22s %-26s %6s %6s' % ('板', '闸门', '装前', '装后'))
    ok = 0
    for b, st, n0, n4 in rows:
        print('%-22s %-26s %6s %6s' % (b, st, n0, n4))
        if st == 'PASS':
            ok += 1
    print('\n可安装 %d 块' % ok)
    if os.path.exists(BAKD):
        print('备份 %s' % BAKD)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
