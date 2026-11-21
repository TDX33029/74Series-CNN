#!/usr/bin/env python3
"""深度分析：U7095/U7096 等芯片的走线连接、我的优化目标函数实际做了什么。"""
import json,collections,sys

dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps={c['des']:c for c in dump['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

# 排针网络 y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}

# 所有网络成员(带类型)
def grp(d):
    for pre in ('LED','J','Q','RP','R','U'):
        if d.startswith(pre):return pre
    return '?'
net2=collections.defaultdict(list)
for d,c in comps.items():
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2[p['net']].append((d,p['n'],p['x'],p['y']))

def analyze(des):
    c=comps[des]
    print(f'\n===== {des} @ x={c["x"]:.0f} y={c["y"]:.0f} fp={c["fp"][:30]} =====')
    # 该芯片每个引脚网络 + 网络里还有谁 + 排针pin位置
    for p in sorted(c['pins'],key=lambda p:int(p['n']) if p['n'].isdigit() else 99):
        n=p['net']
        if not n or norm(n) in SKIP:continue
        members=net2[n]
        others=[(d,pn) for d,pn,x,y in members if d!=des]
        jy=[f"{y:.0f}" for d,pn,x,y in members if d.startswith('J')]
        # 其他芯片及其x
        ux=[(d,round(x)) for d,pn,x,y in members if d.startswith('U')]
        print(f'  pin{p["n"]:>3s} {n[:42]:42s} | 排针y={jy} | 其他U={ux[:6]}')

analyze('U7095')
analyze('U7096')

# 统计 U7095/U7096 各接几个排针网络, 排针y分布
print('\n=== U7095/U7096 排针连接汇总 ===')
for des in ('U7095','U7096','U7092','U7091'):
    c=comps[des]
    jnets=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ys=[net_y[n] for n in jnets]
    print(f'  {des}: 连{len(jnets)}个排针网络, 排针y范围[{min(ys):.0f},{max(ys):.0f}], 均值{sum(ys)/len(ys):.0f}, 本芯片y={c["y"]:.0f}')

# 全板: 每片芯片的排针连接数 vs 当前x (看"靠排针侧"的芯片是否真的是排针连接最多的)
print('\n=== 各列芯片的排针连接总数 (左列应更高才合理) ===')
col=collections.defaultdict(lambda:[0,0])
for d,c in comps.items():
    if not d.startswith('U'):continue
    x=round(c['x'])
    jn=sum(1 for p in c['pins'] if p['net'] in net_y)
    col[x][0]+=jn;col[x][1]+=1
for x in sorted(col):
    print(f'  x={x:5d}: 排针连接总数={col[x][0]:3d}, 芯片数={col[x][1]}, 平均={col[x][0]/col[x][1]:.1f}')
