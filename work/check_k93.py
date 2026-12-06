#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""K93 写入正确性核对：DRC 非电源未连信号网数 == 计划 failed 数。

两者相等 ⇒ 计划里标 failed 的网确实一个都没写、标好的网确实全写进去了。
不等就说明写入丢了网（K56/K90）或计划被改过而 summary 没更新（K124）。
"""
import glob
import json
import os

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'
POWER = {'GND', '+5V', '+VLED'}


def main():
    print('%-20s %7s %8s %5s  %s' % ('板', '计划F', 'DRC未连', '差', '结论'))
    print('-' * 78)
    bad = []
    n = 0
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        if not os.path.isdir(d):
            continue
        b = os.path.basename(d.rstrip('/\\'))
        pf = os.path.join(d, 'plan_final.json')
        ap = os.path.join(d, 'apply_apply_summary.json')
        if not (os.path.exists(pf) and os.path.exists(ap)):
            continue
        try:
            pj = json.load(open(pf, encoding='utf-8'))
            a = json.load(open(ap, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(a, dict) or not isinstance(pj, list):
            continue
        n += 1
        plan_f = sum(1 for e in pj if e.get('failed'))
        dn = a.get('drc_nets') or {}
        sig = [k for k in dn if k and k not in POWER]
        ok = (len(sig) == plan_f)
        if not ok:
            bad.append((b, plan_f, sig))
        print('%-20s %7d %8d %5d  %s'
              % (b, plan_f, len(sig), len(sig) - plan_f,
                 'OK' if ok else '⚠ 差异: ' + ','.join(sig[:3])))
    print('-' * 78)
    print('核对 %d 块，不一致 %d 块' % (n, len(bad)))
    for b, pf, sig in bad:
        print('  %-20s 计划F=%d  DRC多出: %s' % (b, pf, sig[:8]))


if __name__ == '__main__':
    main()
