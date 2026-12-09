#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-3 上板前核查（只读快照 after6）：
1) 280fad3e 段沿线填充采样 + 附近过孔/焊盘
2) J1.9/J1.10 首段咬合与前置连接段的 seg_bad 复验
3) 新过孔 via_bad 复验（剔除自身孔伪报）
"""
import json, math, os, sys
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X, fills as FIL

SNAP = '.work_route_20261205/bridge/B04R_CONV1-3_snap_after6.json'
snap = json.load(open(SNAP, encoding='utf-8'))
d = X.build(snap)
fl = FIL.load(SNAP)
entry30 = [(n, l, r, b) for (n, l, r, b) in fl if n == '+VLED' and l == 18][0]

print('=== 280fad 沿线采样 (y=633, x 3440..3480) entry30 inside:')
row = ''
for x in range(3440, 3481, 2):
    row += '1' if FIL.inside([entry30], '+VLED', 18, float(x), 633.0) else '0'
print(' ', row, ' (x=3440 起每2mil)')
print('=== 附近 vias (x 3400..3550, y 560..710):')
for v in snap['copper']['vias']:
    if 3400 < float(v['x']) < 3550 and 560 < float(v['y']) < 710:
        print('  %s (%s,%s) dia=%s hole=%s id=%s' % (v.get('net'), v['x'], v['y'], v.get('diameter'), v.get('holeDiameter'), str(v.get('primitiveId'))[:8]))
print('=== 附近 pads 非+VLED (x 3400..3550, y 560..710):')
for c in snap['components']:
    for p in c.get('pads') or []:
        if 3400 < float(p['x']) < 3550 and 560 < float(p['y']) < 710 and p.get('net') != '+VLED':
            print('  %s.%s %s (%s,%s)' % (c.get('designator'), p.get('padNumber'), p.get('net'), p['x'], p['y']))

def get_pad(des, pin):
    for c in snap['components']:
        if c.get('designator') == des:
            for p in c.get('pads') or []:
                if str(p.get('padNumber')) == pin:
                    return p
    return None

print('\n=== 首段咬合复验:')
for des, pin in (('J1', '9'), ('J1', '10')):
    p = get_pad(des, pin)
    pad = [q for q in d['pads'] if abs(q[2] - float(p['x'])) < 0.01 and abs(q[3] - float(p['y'])) < 0.01]
    print(' %s.%s center=(%.2f,%.2f) pad_model=%s' % (des, pin, float(p['x']), float(p['y']), pad))

checks = [
    ('J1.9 前置 L18 中心->(130,480)', 18, 155.04, 464.17, 130.0, 480.0),
    ('J1.9 前置 L18 中心->(130,464.17)->(130,480) 横段', 18, 155.04, 464.17, 130.0, 464.17),
    ('J1.9 原首段 L18 (130,480)->(130,520)', 18, 130.0, 480.0, 130.0, 520.0),
    ('J1.10 前置 L1 (66.61,507.7)->(80,510)', 1, 66.61, 507.7, 80.0, 510.0),
    ('J1.10 原首段 L1 (70,510)->(80,510)', 1, 70.0, 510.0, 80.0, 510.0),
]
for name, lay, x1, y1, x2, y2 in checks:
    bad = X.seg_bad(d, '+VLED', lay, x1, y1, x2, y2, 6.0)
    print(' %-46s bad=%s' % (name, bad[:4] if bad else '[]'))

print('\n=== 新过孔 via_bad 复验:')
for (vx, vy) in [(120.0, 930.0), (90.0, 1500.0), (80.0, 510.0), (130.0, 610.0)]:
    bad = X.via_bad(d, '+VLED', vx, vy)
    bad = [t for t in bad if not (t[0] == 'hole' and abs(math.hypot(0, 0)) >= 0 and t[2] < -5)]
    selfonly = [t for t in bad if t[0] == 'hole' and abs(t[2] + 11.81) < 0.1]
    real = [t for t in bad if t not in selfonly]
    print(' via (%g,%g): real_bad=%s self_pseudo=%d' % (vx, vy, real[:4], len(selfonly)))

print('\n=== J1.10 与 J1.9 路径交汇:')
print(' J1.10 L18 段 (110,610)->(110,530)；J1.9 L18 段 (110,530)->(110,890)：在 (110,530) 端点相接')
print(' (110,530) 在 entry30 内:', FIL.inside([entry30], '+VLED', 18, 110.0, 530.0))
print(' (90,1500) goal 点 x=90 在 entry30 内:', FIL.inside([entry30], '+VLED', 18, 90.0, 1500.0))
