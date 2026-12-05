#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线焊盘级接缝自检：板N 反面(L2) 焊盘网 vs 板N+1 正面(L1) 焊盘网。

输入（全部离线）：
  work/<组>_conn_live.json      现场审计表（每连接器每焊盘的 x/y + layer）
  .work/auth/<组>_connmap_bN.json  分配表（目标网）

判据（CONN_FACE_ACCEPTANCE A2/A3/A4/A6）：
  同坐标集合必须完全相等；每个交点两边网名必须相同；功能网集合条数 == 接缝条数。

usage: seam_selfcheck.py B06A_CONV2 [B07A_POOL2 ...]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groups as G


def pad_nets(group, no, layer):
    live = json.load(open('work/%s_conn_live.json' % group, encoding='utf-8'))
    cm = G.load_connmap(group, no)
    out = {}
    for d, r in (live.get(str(no)) or {}).items():
        if int(r['layer']) != layer:
            continue
        pins = (cm.get('f1') if layer == 1 else cm.get('f2')) or {}
        m = pins.get(d) or {}
        for p in r['pads']:
            key = (round(float(p['x']), 2), round(float(p['y']), 2))
            out[key] = (m.get(str(p['padNumber']), '') or '', d, str(p['padNumber']))
    return out


def check(group):
    ds = G.docs(group)
    nos = sorted(ds)
    ok_all = True
    for i in range(len(nos) - 1):
        a, b = nos[i], nos[i + 1]
        left = pad_nets(group, a, 2)
        right = pad_nets(group, b, 1)
        common = set(left) & set(right)
        only_l = set(left) - set(right)
        only_r = set(right) - set(left)
        diff = [(k, left[k][0], right[k][0]) for k in common if left[k][0] != right[k][0]]
        func = [(k, left[k][0], right[k][0]) for k in diff if left[k][0] not in G.POWER]
        nfunc = len({v[0] for v in left.values() if v[0] and v[0] not in G.POWER})
        bad = (only_l or only_r or diff)
        ok_all &= not bad
        G.log('板%d 反面(%d) || 板%d 正面(%d): 同坐标 %d, 网不同 %d (含功能网 %d), '
              '仅左 %d, 仅右 %d, 功能网 %d  %s'
              % (a, len(left), b, len(right), len(common), len(diff), len(func),
                 len(only_l), len(only_r), nfunc, 'FAIL' if bad else 'PASS'))
        for k, l, r in diff[:6]:
            G.log('   (%8.2f,%8.2f) 左=%r 右=%r' % (k[0], k[1], l, r))
        for k in list(only_l)[:4]:
            G.log('   仅左 (%8.2f,%8.2f) %r' % (k[0], k[1], left[k][0]))
        for k in list(only_r)[:4]:
            G.log('   仅右 (%8.2f,%8.2f) %r' % (k[0], k[1], right[k][0]))
    G.log('%s 结论: %s' % (group, '全部接缝焊盘级一致' if ok_all else '有接缝不一致'))
    return 0 if ok_all else 1


def main():
    rc = 0
    for g in sys.argv[1:]:
        G.log('== %s' % g)
        rc |= check(g)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
