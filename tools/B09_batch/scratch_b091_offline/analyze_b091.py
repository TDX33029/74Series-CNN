#!/usr/bin/env python3
"""离线分析 B09-1_FC2 board.json：U 尺寸/排针连接、LED 列表、Q/R/RP 按 net 配对。"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B09_batch/data/B09-1_FC2_board.json'
b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}

# ---------- J nets -> ideal y ----------
j = next(c for c in b['comps'] if c['des'].startswith('J'))
jnety = defaultdict(list)
for p in j['pins']:
    jnety[p['net']].append(float(p['y']))
jnety = {k: sum(v) / len(v) for k, v in jnety.items()}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)

# ---------- U ----------
us = sorted(d for d in comps if d.startswith('U'))
print('=== U count=%d ===' % len(us))
print('%-8s %-34s %8s %8s %8s %8s %6s %10s %8s' % (
    'des', 'fp', 'L', 'W', 'xhalf90', 'maxpad', 'nJ', 'idealY', 'nPins'))
ucol = {}
for des in us:
    c = comps[des]
    L, W_ = fpLW(c['fp'])
    # rot90: new x offset = -old y offset; max |new x| + pad radius = 焊盘横向半宽
    maxdy = max(abs(p['y'] - c['y']) for p in c['pins'])
    padr = max(max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    xhalf90 = maxdy + padr
    jp = [p for p in c['pins'] if p['net'] in jnety]
    nj = len(jp)
    iy = sum(jnety[p['net']] for p in jp) / nj if nj else 0.0
    ucol[des] = dict(L=L, W=W_, xhalf=xhalf90, nj=nj, iy=iy, fp=c['fp'])
    print('%-8s %-34s %8.2f %8.2f %8.2f %8.2f %6d %10.1f %8d' % (
        des, c['fp'][:34], L, W_, xhalf90, padr, nj, iy, len(c['pins'])))

# footprint 类型汇总
print('\n=== U footprint 类型汇总 ===')
agg = defaultdict(lambda: [0, 0.0, 0.0, 0])
for des in us:
    k = ucol[des]['fp'].split('_')[0]
    agg[k][0] += 1
    agg[k][1] = max(agg[k][1], ucol[des]['xhalf'])
    agg[k][2] = ucol[des]['L']
    agg[k][3] += ucol[des]['nj']
for k, v in sorted(agg.items()):
    print('  %-12s n=%2d L=%7.2f xhalf90(max)=%7.2f sumJ=%d' % (k, v[0], v[2], v[1], v[3]))

# ---------- LED ----------
print('\n=== LED count=%d ===' % len([d for d in comps if d.startswith('LED')]))
for des in sorted(d for d in comps if d.startswith('LED')):
    c = comps[des]
    print('  %-18s net1=%-12s net2=%-12s' % (des, c['pins'][0]['net'], c['pins'][1]['net']))

# ---------- 配对推导 ----------
leds = [d for d in comps if d.startswith('LED') and d != 'LEDP1']
qs = [d for d in comps if d.startswith('Q')]
rs = [d for d in comps if d.startswith('R') and not d.startswith('RP')]
rps = [d for d in comps if d.startswith('RP')]
print('\n=== Q=%d R=%d RP=%d nonpwrLED=%d ===' % (len(qs), len(rs), len(rps), len(leds)))

def pins_by_net(des):
    return [p['net'] for p in comps[des]['pins']]

q_by_pin3 = {}
for q in qs:
    nets = pins_by_net(q)
    q_by_pin3.setdefault(nets[2], []).append(q)  # Q pin3 接 LED pin1
r_by_pin2 = defaultdict(list)
for r in rs:
    nets = pins_by_net(r)
    r_by_pin2[nets[0]].append(r)  # board R pin 顺序: pins[0]=pin2(接LED/signal), pins[1]=pin1

print('\n--- LED → (Q, Rvled, Rsignal) 配对 ---')
used_q, used_r = set(), set()
for led in sorted(leds):
    c = comps[led]
    n1 = c['pins'][0]['net']  # LED pin1 -> Q pin3
    n2 = c['pins'][1]['net']  # LED pin2 -> Rvled pin2, 或 signal
    candq = q_by_pin3.get(n1, [])
    # 找 Rvled: pin2==n2 且另一脚为 +VLED
    rvs = [r for r in r_by_pin2.get(n2, [])
           if '+VLED' in pins_by_net(r) and r not in used_r]
    # 找 Rsignal: 另一脚 net 属于控制信号(非 +VLED), pin2 net 通常是 LED 功能名
    # 通过 Q pin1 net 连接: Rsignal.pin1 == Q.pin1
    q = candq[0] if len(candq) == 1 else None
    qpin1 = pins_by_net(q)[0] if q else None
    rsig = [r for r in rs if r not in used_r and r not in rvs
            and qpin1 in pins_by_net(r)]
    print('%-20s n1=%-10s n2=%-12s Q=%-8s(%s) Rvled=%-8s Rsignal=%s' % (
        led, n1, n2,
        q, ('OK' if q else '??'),
        rvs[0] if len(rvs) == 1 else str(rvs),
        rsig[0] if len(rsig) == 1 else str(rsig)))
    if q: used_q.add(q)
    used_r.update(rvs[:1]); used_r.update(rsig[:1])

print('\n未使用 Q:', sorted(set(qs) - used_q))
print('未使用 R:', sorted(set(rs) - used_r))
print('重复检查: used_q=%d used_r=%d' % (len(used_q), len(used_r)))
print('RP:', [(d, pins_by_net(d)) for d in rps])
