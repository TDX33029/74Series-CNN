#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线准备（不碰 EDA）：raw dump -> 平移+细条修正 -> 规划器副本适配。"""
import collections
import json
import os
import re
import shutil
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
RAW = ROOT + '/.work_route_20261205/backplane_dump_raw.json'
OUTDIR = ROOT + '/.work_route_20261205/backplane_route'
LIB = OUTDIR + '/lib'
BW, BH = 12598.4252, 3937.0079
MINX, MINY = 0.0, -3937.0079


def main():
    os.makedirs(LIB, exist_ok=True)
    d = json.load(open(RAW, encoding='utf-8'))
    comps = d.get('components') or []
    routed = d.get('routedLines') or []
    print('raw comps=%d routedLines=%d copperLayers=%s' % (len(comps), len(routed), d.get('copperLayers')))
    if routed:
        print('!! WARNING: board already has routed lines:', len(routed))
    dx, dy = -MINX, -MINY
    sliver_fixes = 0
    for c in comps:
        if c.get('x') is not None:
            c['x'] += dx
            c['y'] += dy
        b = c.get('bbox') or {}
        for k in ('minX', 'maxX'):
            if k in b:
                b[k] += dx
        for k in ('minY', 'maxY'):
            if k in b:
                b[k] += dy
        for p in c.get('pads') or []:
            p['x'] += dx
            p['y'] += dy
            s = p.get('shape') or []
            if len(s) >= 3 and isinstance(s[1], (int, float)) and isinstance(s[2], (int, float)):
                lo, hi = min(s[1], s[2]), max(s[1], s[2])
                if lo < 5 and hi >= 20:
                    s[1] = hi
                    s[2] = hi
                    p['shape'] = s
                    w = max(p.get('width') or 0, p.get('height') or 0)
                    p['width'] = w
                    p['height'] = w
                    sliver_fixes += 1
    out_dump = OUTDIR + '/dump_translated.json'
    json.dump(d, open(out_dump, 'w', encoding='utf-8'))
    print('sliver fixes:', sliver_fixes, '->', out_dump)
    # 网清单
    nets = collections.defaultdict(int)
    for c in comps:
        for p in c.get('pads') or []:
            if p.get('net'):
                nets[p['net']] += 1
    routable = {n: c for n, c in nets.items()
                if n not in ('GND', '+5V', '+VLED') and not n.startswith('UNCONNECTED') and c >= 2}
    edges = sum(c - 1 for c in routable.values())
    print('distinct nets=%d routable=%d edges~%d single=%d'
          % (len(nets), len(routable), edges,
             sum(1 for n, c in nets.items() if c < 2)))
    # 规划器副本
    src_v18 = ROOT + '/.work_b04r_route_20261202/scripts/router_v18.py'
    src_neg = ROOT + '/.work_b04r_route_20261202/scripts/router_neg18.py'
    src_ver = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
    src_rb = ROOT + '/.work_b05r_route_20261202/route_board.py'

    def patch(src, dst, pairs):
        txt = open(src, encoding='utf-8').read()
        counts = {}
        for a, b in pairs:
            counts[a] = txt.count(a)
            txt = txt.replace(a, b)
        open(dst, 'w', encoding='utf-8').write(txt)
        print('patched %s counts=%s' % (os.path.basename(dst), counts))
        return counts

    patch(src_v18, LIB + '/router_v18.py',
          [('BOARD_W, BOARD_H = 3937.008, 3228.346',
            'BOARD_W, BOARD_H = 12598.4252, 3937.0079')])
    patch(src_neg, LIB + '/router_neg18.py',
          [("sys.path.insert(0, '.work_b04r_route_20261202/scripts')",
            "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))")])
    patch(src_ver, LIB + '/verify_plan.py',
          [('3937.008', '12598.4252'), ('3228.346', '3937.0079')])
    # route_board 副本：改三条路径
    txt = open(src_rb, encoding='utf-8').read()
    txt = re.sub(r"ROUTER = os\.environ\.get\('ROUTER_SCRIPT', '[^']+'\)",
                 "ROUTER = os.environ.get('ROUTER_SCRIPT', '%s/lib/router_neg18.py')" % OUTDIR, txt)
    txt = txt.replace("VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'",
                      "VERIFY = '%s/lib/verify_plan.py'" % OUTDIR)
    open(LIB + '/route_board.py', 'w', encoding='utf-8').write(txt)
    print('route_board copy written; ROUTER_SCRIPT env can override')
    # LAYERS 核对（v18 副本与 verify 副本）
    for f in ('router_v18.py', 'verify_plan.py'):
        t = open(LIB + '/' + f, encoding='utf-8').read()
        m = re.search(r'LAYERS\s*=\s*\[([^\]]+)\]', t)
        m2 = re.search(r'LAYER_IDS\s*=\s*\{([^}]+)\}', t)
        print(f, 'LAYERS=', m.group(0)[:80] if m else None, '| LAYER_IDS=', m2.group(0)[:100] if m2 else None)
    json.dump({'sliver_fixes': sliver_fixes, 'routed_lines_raw': len(routed),
               'routable_nets': len(routable), 'edges_est': edges,
               'dump_translated': out_dump},
              open(OUTDIR + '/prep_summary.json', 'w', encoding='utf-8'), indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
