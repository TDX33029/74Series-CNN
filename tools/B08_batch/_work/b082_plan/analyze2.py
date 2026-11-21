#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计算 U 排针理想y、U间连接、LED-Q-R 网表配对。"""
import json, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
B = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B08_batch\data\B08-2_FC1_board.json', encoding='utf-8'))
comps = B['comps']
by = {c['des']: c for c in comps}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}

# ---- J net -> ideal y ----
j = next(c for c in comps if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}
print('=== J 网络理想y (共%d) ===' % len(net_y))
for n,y in sorted(net_y.items(), key=lambda kv: kv[1]):
    print(f'  {y:8.1f}  {n}')

print('\n=== U 排针理想y / 连接J网络数 / 全部网络集 ===')
us = [c for c in comps if c['des'].startswith('U')]
uinfo = {}
for c in us:
    nets = set(p['net'] for p in c['pins'] if p['net'])
    jn = set(n for n in nets if n in net_y)
    ideal = sum(net_y[n] for n in jn)/len(jn) if jn else None
    uinfo[c['des']] = dict(ideal=ideal, jn=jn, nets=nets, L=c['L'] if 'L' in c else None)
    print(f"{c['des']:8s} ideal={ideal if ideal is not None else float('nan'):8.1f} nJ={len(jn):2d} nets={len(nets)}")

print('\n=== U-U 强连接 (共享非电源网络数, >=2) ===')
for i,c in enumerate(us):
    a=uinfo[c['des']]['nets']
    row=[]
    for d in us:
        if d['des']==c['des']: continue
        shared=len(a & uinfo[d['des']]['nets'])
        if shared>=2: row.append(f"{d['des']}({shared})")
    if row: print(f"{c['des']:8s}: "+', '.join(row))

# ---- LED-Q-R pair by net ----
leds=[c for c in comps if c['des'].startswith('LED')]
qs=[c for c in comps if c['des'].startswith('Q')]
rs=[c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps=[c for c in comps if c['des'].startswith('RP')]
def nets(c): return set(p['net'] for p in c['pins'] if p['net'])
print('\n=== LED -> Q + R1k(signal) + R10k(vled) 网表配对 ===')
usedq=set(); usedr=set()
for led in sorted(leds,key=lambda z:z['des']):
    ln=nets(led)
    if led['des']=='LEDP1':
        print(f"{led['des']:32s} => POWER, RP候选nets={[sorted(nets(r)) for r in rps]}")
        continue
    # Q: 包含LED 1个net, 且另1 net非LED net
    candq=[q for q in qs if (nets(q)&ln) and q['des'] not in usedq]
    # vled R: 包含LED某net且含+VLED
    candv=[r for r in rs if (net for net in [])]  # placeholder
    candv=[r for r in rs if '+VLED' in nets(r) and (nets(r)&ln) and r['des'] not in usedr]
    # signal R: 包含Q的另一net, 且含FC_信号net
    pairs=[]
    for q in candq:
        oth=list(nets(q)-ln-{'GND'})
        candS=[r for r in rs if r['des'] not in usedr and (nets(r)&set(oth)) and any('/B08' in x or x in ('CLK',) for x in nets(r))]
        for r in candv:
            for s in candS:
                if s['des']!=r['des']:
                    pairs.append((q,r,s,oth))
    if len(pairs)==1:
        q,r,s,oth=pairs[0]
        usedq.add(q['des']); usedr.add(r['des']); usedr.add(s['des'])
        print(f"{led['des']:32s} LEDnets={sorted(ln)} => Q={q['des']:5s} Rvled={r['des']:5s} Rsig={s['des']:5s} qoth={oth}")
    else:
        print(f"!! {led['des']}: pairs={len(pairs)} candq={[q['des'] for q in candq]} candv={[r['des'] for r in candv]}")
print('未用Q:',[q['des'] for q in qs if q['des'] not in usedq])
print('未用R:',[r['des'] for r in rs if r['des'] not in usedr])
print('RP:',[(r['des'],sorted(nets(r))) for r in rps])
