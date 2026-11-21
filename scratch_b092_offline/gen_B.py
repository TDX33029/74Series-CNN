#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-2_FC2 阶段B：按网表 net 严格配对 LED/Q/R/RP，输出 layout 的 B 部分。纯离线。"""
import json, collections

BOARD = 'tools/B09_batch/data/B09-2_FC2_board.json'
b = json.load(open(BOARD, encoding='utf-8'))
CS = {c['des']: c for c in b['comps']}
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3', ''}

LED_X = 3845.5
Q_X = 3535.0
R_LED_X = 3603.0     # +VLED 限流电阻
R_BASE_X = 3467.0    # 信号/基极电阻
RP_X = 3535.0

# 21 LED 分组：从上往下 数据18 -> 控制2 -> 电源1
DATA = [
    'LED_FC2_SAT_FLAG', 'LED_FC2_ACC19',
    'LED_PSUM0', 'LED_PSUM1', 'LED_PSUM4', 'LED_PSUM5',
    'LED_PSUM6', 'LED_PSUM7', 'LED_PSUM10', 'LED_PSUM11',
    'LED_PSUM16', 'LED_PSUM17', 'LED_PSUM_C0', 'LED_PSUM_C1',
    'LED_S12_10', 'LED_S12_11', 'LED_S12_16', 'LED_S34_10',
]
CTRL = ['LED_CLK', 'LED_SHIFT_EN']
NONPWR = DATA + CTRL

def norm(n): return (n or '').upper()

def build():
    led_y = {}
    for i, d in enumerate(DATA):
        led_y[d] = -560.0 - 122.0*i
    for i, d in enumerate(CTRL):
        led_y[d] = -2826.0 - 122.0*i
    led_y['LEDP1'] = -3140.0
    assert len(led_y) == 21
    layout = {d: {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1} for d, y in led_y.items()}

    qs  = [c for c in CS.values() if c['des'].startswith('Q')]
    rs  = [c for c in CS.values() if c['des'].startswith('R') and not c['des'].startswith('RP')]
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
    rows = []
    for d in NONPWR:
        led = CS[d]
        lnets = set(p.get('net') for p in led['pins'])
        qc = [t[1] for n in lnets for t in idx.get(n, []) if t[0] == 'Q']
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
        usedq.add(qdes); usedr |= {rled, rbase}
        y = led_y[d]
        layout[qdes]  = {'x': Q_X,      'y': y, 'rot': 90, 'layer': 2}
        layout[rled]  = {'x': R_LED_X,  'y': y, 'rot': 90, 'layer': 2}
        layout[rbase] = {'x': R_BASE_X, 'y': y, 'rot': 90, 'layer': 2}
        rows.append((d, y, qdes, rled, rbase))
    assert usedq == set(c['des'] for c in qs), 'Q 未全用'
    assert usedr == set(c['des'] for c in rs), 'R 未全用'
    assert len(rps) == 1
    layout[rps[0]['des']] = {'x': RP_X, 'y': led_y['LEDP1'], 'rot': 90, 'layer': 2}
    return layout, rows, led_y

if __name__ == '__main__':
    lay, rows, ly = build()
    json.dump({'layout': lay, 'rows': rows, 'led_y': ly},
              open('scratch_b092_offline/B_result.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('B entries', len(lay), '(LED21 Q%d R%d RP1)' % (
        len([d for d in lay if d.startswith('Q')]),
        len([d for d in lay if d.startswith('R') and not d.startswith('RP')])))
    for d, y, q, rl, rb in rows:
        print('  %-20s y=%7.0f Q=%-7s Rled=%-7s Rbase=%s' % (d, y, q, rl, rb))
