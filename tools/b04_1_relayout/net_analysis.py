#!/usr/bin/env python3
"""分析 B04-1 网表: 构建 网络->成员(排针/芯片/LED) 映射, 统计芯片间连接权重、排针-芯片、芯片-LED。"""
import json,sys,collections

dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps=dump['comps']
# net -> set of (prefix, unit, pin)   prefix: J/U/LED/Q/R/RP
net2=collections.defaultdict(list)
for c in comps:
    des=c['des']
    for p in c['pins']:
        if p['net'] and not p['net'].upper() in ('GND','VCC','+5V','+VLED','VLED','+3V3'):
            net2[p['net']].append((des,p['n']))

def group(des):
    for pre in ('LED','J','U','Q','RP','R'):
        if des.startswith(pre):return pre
    return des[:1]

# 芯片间连接权重
uw=collections.Counter(); uj=collections.Counter(); uled=collections.Counter()
pin_of={c['des']:{p['n']:p['net'] for p in c['pins']} for c in comps}
for net,members in net2.items():
    units=sorted(set(group(d) for d,_ in members))
    us=sorted(set(d for d,_ in members if d.startswith('U')))
    js=sorted(set(d for d,_ in members if d.startswith('J')))
    leds=sorted(set(d for d,_ in members if d.startswith('LED')))
    # U-U
    for i in range(len(us)):
        for j in range(i+1,len(us)):
            uw[(us[i],us[j])]+=1
    # J-U
    for jj in js:
        for u in us:uj[(jj,u)]+=1
    # U-LED
    for u in us:
        for l in leds:uled[(u,l)]+=1

print('=== 芯片位号及其连接网络数 ===')
for c in sorted([c for c in comps if c['des'].startswith('U')],key=lambda c:c['des']):
    nets=set(p['net'] for p in c['pins'] if p['net'] and p['net'].upper() not in ('GND','VCC','+5V','+VLED','VLED','+3V3'))
    print(f"  {c['des']:8s} {len(c['pins']):2d}脚 {len(nets):2d}网络  fp={c['fp'][:28]}")

print('\n=== 排针(J)-芯片 连接 (按网络数排序, 前40) ===')
for (j,u),n in sorted(uj.items(),key=lambda x:-x[1])[:40]:
    print(f'  {j} <-> {u:8s} : {n}')

print('\n=== 芯片-芯片 连接权重 (前50) ===')
for (a,b),n in sorted(uw.items(),key=lambda x:-x[1])[:50]:
    print(f'  {a:8s} <-> {b:8s} : {n}')

print('\n=== 芯片-LED 连接 (前60) ===')
for (u,l),n in sorted(uled.items(),key=lambda x:-x[1])[:60]:
    print(f'  {u:8s} -> {l:20s} : {n}')

# 每片芯片的总连接度(权重和)
deg=collections.Counter()
for (a,b),n in uw.items():deg[a]+=n;deg[b]+=n
for (j,u),n in uj.items():deg[u]+=n
for (u,l),n in uled.items():deg[u]+=n
print('\n=== 芯片总连接度(信号流重要性) ===')
for u,n in deg.most_common():
    print(f'  {u:8s} deg={n}')
