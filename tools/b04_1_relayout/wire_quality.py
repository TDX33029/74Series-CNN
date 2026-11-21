#!/usr/bin/env python3
"""量化走线质量：
1) 排针每个网络的 y 位置(固定)
2) 每片芯片连接的排针网络 -> 理想 y(加权) -> 与当前 y 的偏差
3) 芯片间强连接(>=4线)的曼哈顿距离
"""
import json,sys,collections

dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps={c['des']:c for c in dump['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

# 排针网络 -> y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}

# 每片芯片连接的排针网络
print('=== 芯片 vs 排针 理想y / 当前y 偏差 (偏差大=走线绕远) ===')
rows=[]
for des,c in comps.items():
    if not des.startswith('U'):continue
    jnets=set()
    for p in c['pins']:
        if p['net'] in net_y: jnets.add(p['net'])
    if not jnets:continue
    ys=[net_y[n] for n in jnets]
    ideal=sum(ys)/len(ys)
    cur=c['y']
    rows.append((abs(cur-ideal),des,cur,ideal,len(jnets)))
rows.sort(reverse=True)
for d,des,cur,ideal,n in rows:
    print(f'  {des:8s} 当前y={cur:8.1f} 排针理想y={ideal:8.1f} 偏差={d:7.1f} (连{n}个排针网络)')
print(f'\n总偏差(越小越好) = {sum(r[0] for r in rows):.0f}, 平均={sum(r[0] for r in rows)/len(rows):.1f}')

# 排针网络在 y 上的"注入区间" -> 哪些芯片应放哪
print('\n=== 排针网络 y 分布(从顶到底) ===')
for n,y in sorted(net_y.items(),key=lambda x:-x[1]):
    print(f'  y={y:8.0f}  {n}')

# 芯片间强连接曼哈顿距离(当前坐标)
print('\n=== 芯片间强连接(>=4线) 当前曼哈顿距离 (越小越好) ===')
uw=collections.Counter()
net2u=collections.defaultdict(set)
for des,c in comps.items():
    if not des.startswith('U'):continue
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(des)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):uw[(us[i],us[k])]+=1
strong=[(a,b,n) for (a,b),n in uw.items() if n>=4]
wire=0
for a,b,n in strong:
    ca,cb=comps[a],comps[b]
    dist=abs(ca['x']-cb['x'])+abs(ca['y']-cb['y'])
    wire+=dist*n
for a,b,n in sorted(strong,key=lambda t:-(abs(comps[t[0]]['x']-comps[t[1]]['x'])+abs(comps[t[0]]['y']-comps[t[1]]['y'])))[:20]:
    ca,cb=comps[a],comps[b]
    dist=abs(ca['x']-cb['x'])+abs(ca['y']-cb['y'])
    print(f'  {a:8s}({ca["x"]:.0f},{ca["y"]:.0f}) <-> {b:8s}({cb["x"]:.0f},{cb["y"]:.0f}) {n}线 距={dist:.0f}')
print(f'\n强连接加权总线长(越小越好) = {wire:.0f}, 强连接对数={len(strong)}')
