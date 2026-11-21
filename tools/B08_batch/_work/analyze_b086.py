#!/usr/bin/env python3
"""离线分析 B08-6_FC1：样板 B06-3 LED 顺序 + 本板 U 连接/排针理想y + LED/Q/R/RP 配对"""
import json, re
from collections import defaultdict

PWD = 'tools/'

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

print('========== 样板 B06-3 (21LED) ==========')
s = json.load(open(PWD+'B06_batch/applied/B06-3_CONV2_before.json', encoding='utf-8'))
sc = s['comps']
print('comps', len(sc))
s_leds = sorted([c for c in sc if c['des'].startswith('LED')], key=lambda c: -float(c['y']))
print('--- LED 从上到下 (top=y大) ---')
for c in s_leds:
    print(f"  y={float(c['y']):9.1f} x={float(c['x']):8.1f} {c['des']:24s} nets={[p['net'] for p in c['pins']]}")
gaps = [round(float(s_leds[i]['y'])-float(s_leds[i+1]['y']),1) for i in range(len(s_leds)-1)]
print('LED 相邻 y 差:', gaps)
print('--- U 列 x 分布 (sample) ---')
su = [c for c in sc if c['des'].startswith('U')]
bx = defaultdict(list)
for c in su:
    bx[round(float(c['x']))].append((c['des'], round(float(c['y']),1)))
for x in sorted(bx):
    print(f'  x={x}: n={len(bx[x])} {bx[x]}')

print()
print('========== 本板 B08-6 ==========')
b = json.load(open(PWD+'B08_batch/data/B08-6_FC1_board.json', encoding='utf-8'))
comps = b['comps']
md = {c['des']: c for c in comps}
us = [c for c in comps if c['des'].startswith('U')]
js = [c for c in comps if c['des'].startswith('J')]

# J net -> y 列表
jnet = defaultdict(list)
for p in js[0]['pins']:
    jnet[p['net']].append(float(p['y']))
print('--- U 列表 (des fp L/W 原x/y/rot, pins) ---')
uinfo = {}
for c in sorted(us, key=lambda c: c['des']):
    L, W = fpLW(c['fp'])
    nets = [p['net'] for p in c['pins']]
    ideal_ys = []
    conn_j = []
    for n in set(nets):
        if n in jnet:
            conn_j.append((n, [round(y,1) for y in jnet[n]]))
            ideal_ys += jnet[n]
    iy = round(sum(ideal_ys)/len(ideal_ys),1) if ideal_ys else None
    uinfo[c['des']] = dict(L=L, W=W, nets=nets, iy=iy, connj=conn_j, obj=c)
    print(f"  {c['des']:8s} fp={c['fp']:42s} L={L} W={W} xy=({c['x']},{c['y']}) rot={c['rot']} idealY={iy} nJnet={len(conn_j)}")
    print(f"      nets={nets}")

print('--- U 之间共享 net 数(强连接) ---')
for i, a in enumerate(sorted(uinfo)):
    row = []
    for bb in sorted(uinfo):
        if a == bb: continue
        common = set(uinfo[a]['nets']) & set(uinfo[bb]['nets'])
        common = {n for n in common if n and not n.startswith('$')}
        if common:
            row.append(f'{bb}:{len(common)}')
    if row:
        print(f'  {a}: ' + ' '.join(row))

print('--- LED 列表 ---')
leds = [c for c in comps if c['des'].startswith('LED')]
for c in sorted(leds, key=lambda c: c['des']):
    print(f"  {c['des']:24s} nets={[p['net'] for p in c['pins']]}")

print('--- Q / R / RP 列表 (pins) ---')
for c in sorted([c for c in comps if c['des'].startswith('Q')], key=lambda c:c['des']):
    print(f"  {c['des']:8s} {c['fp'][:28]:28s} " + ' '.join(f"p{p['n']}={p['net']}" for p in c['pins']))
for c in sorted([c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')], key=lambda c:c['des']):
    print(f"  {c['des']:8s} {c['fp'][:28]:28s} " + ' '.join(f"p{p['n']}={p['net']}" for p in c['pins']))
for c in sorted([c for c in comps if c['des'].startswith('RP')], key=lambda c:c['des']):
    print(f"  {c['des']:8s} {c['fp'][:28]:28s} " + ' '.join(f"p{p['n']}={p['net']}" for p in c['pins']))

# 配对：从 LED 的两个 $2N net 找 Q(pin3) 与 R(上拉,pin2 in led net & pin1=+VLED),再找 R(信号,pin1==Q.pin1 net)
qs = [c for c in comps if c['des'].startswith('Q')]
rs = [c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps = [c for c in comps if c['des'].startswith('RP')]
usedq, usedr = set(), set()
print('--- LED -> Q/R 配对 (按 net) ---')
for led in sorted(leds, key=lambda c: c['des']):
    if led['des'] == 'LEDP1':
        print(f"  {led['des']:24s} -> RP (电源灯) nets={[p['net'] for p in led['pins']]}")
        continue
    lnets = {p['net'] for p in led['pins']}
    qmatch = [q for q in qs if q['des'] not in usedq and any(p['net'] in lnets for p in q['pins'])]
    if len(qmatch) != 1:
        print(f'  !! {led["des"]} Q匹配{len(qmatch)}: {[q["des"] for q in qmatch]}')
        continue
    q = qmatch[0]; usedq.add(q['des'])
    q_sig_nets = {p['net'] for p in q['pins']} - lnets
    r_sig = [r for r in rs if r['des'] not in usedr and any(p['net'] in q_sig_nets and p['n'] == '1' for p in r['pins'])]
    r_pull = [r for r in rs if r['des'] not in usedr and any(p['net'] in lnets and p['n'] == '2' for p in r['pins'])]
    print(f"  {led['des']:24s} -> Q={q['des']:8s} Rsig={[r['des'] for r in r_sig]} Rpull={[r['des'] for r in r_pull]} (qnets={[p['net'] for p in q['pins']]})")
    for r in r_sig + r_pull: usedr.add(r['des'])
print('未用 Q:', [q['des'] for q in qs if q['des'] not in usedq])
print('未用 R:', [r['des'] for r in rs if r['des'] not in usedr])
