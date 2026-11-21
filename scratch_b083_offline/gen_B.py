#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段B生成器：按网表net严格配对 LED/Q/R/RP，输出 layout 的 B 部分。纯离线。"""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaplib import CS, SKIP

LED_X = 3845.5
Q_X = 3535.0
R_LED_X = 3603.0     # +VLED 限流电阻(1k)
R_BASE_X = 3467.0    # 信号/基极电阻(10k)
RP_X = 3535.0

# 21 LED 分组：从上往下 数据11 -> 控制9 -> 电源1
DATA = ['LED_DATA0', 'LED_DATA1', 'LED_DATA2', 'LED_DATA3', 'LED_DATA5', 'LED_DATA6',
        'LED_PSUM0', 'LED_PSUM1', 'LED_PSUM2', 'LED_PSUM3', 'LED_PSUM_C0']
CTRL = ['LED_A_LAT0', 'LED_A_LAT1', 'LED_A_LAT2', 'LED_A_LOAD', 'LED_B_LOAD', 'LED_CLK',
        'LED_FC1_REQ_QSTB', 'LED_MEM_STAT_NWE', 'LED_SHIFT_EN']
NONPWR = DATA + CTRL

def norm(n): return (n or '').upper()

def build(shift_qr=0.0, qx=None, rledx=None, rbasex=None):
    qx = Q_X + shift_qr if qx is None else qx
    rledx = R_LED_X + shift_qr if rledx is None else rledx
    rbasex = R_BASE_X + shift_qr if rbasex is None else rbasex
    layout = {}
    led_y = {}
    for i, d in enumerate(DATA):
        led_y[d] = -560.0 - 122.0 * i
    for i, d in enumerate(CTRL):
        led_y[d] = -1972.0 - 122.0 * i
    led_y['LEDP1'] = -3140.0
    for d, y in led_y.items():
        layout[d] = {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1}

    qs = [c for c in CS.values() if c['des'].startswith('Q')]
    rs = [c for c in CS.values() if c['des'].startswith('R') and not c['des'].startswith('RP')]
    rps = [c for c in CS.values() if c['des'].startswith('RP')]
    byq = {c['des']: c for c in qs}; byr = {c['des']: c for c in rs}
    idx = collections.defaultdict(list)
    for typ, arr in [('Q', qs), ('R', rs)]:
        for c in arr:
            for pin in c['pins']:
                n = pin.get('net')
                if n and n not in SKIP and not n.startswith('UNCONNECTED'):
                    idx[n].append((typ, c['des']))

    usedq, usedr = set(), set()
    pair_rows = []
    for d in NONPWR:
        led = CS[d]
        lnets = set(p.get('net') for p in led['pins'])
        qc = []
        for n in lnets:
            qc += [t[1] for t in idx.get(n, []) if t[0] == 'Q']
        qdes = sorted(set(qc))[0]
        q = byq[qdes]
        qnets = set(p.get('net') for p in q['pins'])
        other = [n for n in lnets if n not in qnets]
        rled = [t[1] for n in other for t in idx.get(n, []) if t[0] == 'R' and t[1] not in usedr]
        qsig = [n for n in qnets if n not in lnets and norm(n) not in SKIP]
        rbase = [t[1] for n in qsig for t in idx.get(n, []) if t[0] == 'R' and t[1] not in usedr and t[1] not in rled]
        assert rled and rbase and qdes not in usedq, (d, qdes, rled, rbase)
        rled, rbase = rled[0], rbase[0]
        assert rled not in usedr and rbase not in usedr
        usedq.add(qdes); usedr.add(rled); usedr.add(rbase)
        y = led_y[d]
        layout[qdes] = {'x': qx, 'y': y, 'rot': 90, 'layer': 2}
        layout[rled] = {'x': rledx, 'y': y, 'rot': 90, 'layer': 2}
        layout[rbase] = {'x': rbasex, 'y': y, 'rot': 90, 'layer': 2}
        pair_rows.append((d, y, qdes, rled, rbase))
    assert usedq == set(c['des'] for c in qs), 'Q 未全用'
    assert usedr == set(c['des'] for c in rs), 'R 未全用'
    assert len(rps) == 1
    layout[rps[0]['des']] = {'x': RP_X + shift_qr, 'y': led_y['LEDP1'], 'rot': 90, 'layer': 2}
    return layout, pair_rows, led_y

if __name__ == '__main__':
    lay, rows, ly = build()
    print('B entries', len(lay), '(LED21 Q%d R%d RP1)' % (
        len([d for d in lay if d.startswith('Q')]), len([d for d in lay if d.startswith('R') and not d.startswith('RP')])))
    for d, y, q, rl, rb in rows:
        print('  %-20s y=%7.0f Q=%-7s Rled=%-7s Rbase=%s' % (d, y, q, rl, rb))
