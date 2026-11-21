#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线分析 B09-4_FC2 board.json：U 尺寸/排针连接/封装、LED 列表(net)、Q/R/RP 按 net 配对。"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B09_batch/data/B09-4_FC2_board.json'
b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}

SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}

# ---------- J nets -> ideal y (与 pin_deviation.py 一致: net set 去重, 跳电源地) ----------
j = next(c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED'))
jn = defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        jn[p['net']].append(float(p['y']))
jn = {k: sum(v) / len(v) for k, v in jn.items()}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)

# ---------- U ----------
us = sorted((d for d in comps if d.startswith('U')), key=lambda x: int(re.sub(r'\D', '', x) or 0))
print('=== U count=%d ===' % len(us))
print('%-9s %-34s %7s %7s %8s %8s %5s %9s %6s' % (
    'des', 'fp', 'L', 'W', 'xhalf90', 'maxdy', 'nJ', 'idealY', 'nPins'))
ug = {}
for des in us:
    c = comps[des]
    L, W_ = fpLW(c['fp'])
    padr = max(max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    maxdy = max(abs(p['x'] - c['x']) for p in c['pins'])  # rot90 后 pad 的 y 偏移
    xhalf = max(abs(p['y'] - c['y']) for p in c['pins']) + padr  # rot90 后 pad 横向半宽
    jnets = set(p['net'] for p in c['pins'] if p['net'] in jn)
    iy = sum(jn[n] for n in jnets) / len(jnets) if jnets else None
    ug[des] = dict(L=L, W=W_, maxdy=maxdy, xhalf=xhalf, padr=padr, nj=len(jnets), iy=iy,
                   fp=c['fp'])
    print('%-9s %-34s %7.2f %7.2f %8.2f %8.2f %5d %9s %6d' % (
        des, c['fp'][:34], L, W_, xhalf, maxdy, len(jnets),
        ('%.1f' % iy) if iy is not None else 'None', len(c['pins'])))

print('\n=== U footprint 类型汇总 ===')
agg = defaultdict(lambda: [0, 0.0, 0.0])
for des in us:
    k = ug[des]['fp'].split('_')[0]
    agg[k][0] += 1
    agg[k][1] = max(agg[k][1], ug[des]['xhalf'])
    agg[k][2] = ug[des]['L']
for k, v in sorted(agg.items()):
    print('  %-14s n=%2d L=%7.2f xhalf90(max)=%7.2f' % (k, v[0], v[2], v[1]))

# ---------- LED ----------
leds = sorted((d for d in comps if d.startswith('LED')))
print('\n=== LED count=%d ===' % len(leds))
for des in leds:
    c = comps[des]
    print('  %-20s p1=%-12s p2=%-12s' % (des, c['pins'][0]['net'], c['pins'][1]['net']))

# ---------- 配对推导 ----------
qs = sorted((d for d in comps if d.startswith('Q')))
rs = sorted((d for d in comps if d.startswith('R') and not d.startswith('RP')))
rps = sorted((d for d in comps if d.startswith('RP')))
print('\n=== Q=%d R=%d RP=%d ===' % (len(qs), len(rs), len(rps)))

def nets_of(des):
    return [p['net'] for p in comps[des]['pins']]

q3 = defaultdict(list)
for q in qs:
    q3[nets_of(q)[2]].append(q)  # Q pin3 接 LED pin1
r2 = defaultdict(list)
for r in rs:
    r2[nets_of(r)[0]].append(r)  # board R pin 顺序: pins[0]=pin2(接LED/signal), pins[1]=pin1

print('\n--- LED(非LEDP1/LEDP2) → (Q, Rvled, Rsignal) 配对 ---')
used_q, used_r = set(), set()
nonpwr = [d for d in leds if d not in ('LEDP1', 'LEDP2')]
for led in nonpwr:
    c = comps[led]
    n1, n2 = c['pins'][0]['net'], c['pins'][1]['net']
    candq = [q for q in q3[n1] if q not in used_q]
    rv = [r for r in r2[n2] if '+VLED' in nets_of(r) and r not in used_r]
    q = candq[0] if len(candq) == 1 else None
    qp1 = nets_of(q)[0] if q else None
    rg = [r for r in rs if r not in used_r and r not in rv and qp1 and qp1 in nets_of(r)]
    print('%-20s n1=%-10s n2=%-12s Q=%-8s Rvled=%-8s Rsignal=%s' % (
        led, n1, n2, q if q else str(candq),
        rv[0] if len(rv) == 1 else str(rv),
        rg[0] if len(rg) == 1 else str(rg)))
    if q: used_q.add(q)
    used_r.update(rv[:1]); used_r.update(rg[:1])
print('\n未使用 Q:', sorted(set(qs) - used_q))
print('未使用 R:', sorted(set(rs) - used_r))
print('RP:', [(d, nets_of(d)) for d in rps])
print('LEDP1:', nets_of('LEDP1'), 'LEDP2:', nets_of('LEDP2'))
