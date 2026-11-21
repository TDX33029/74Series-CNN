#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精确测量每片 U 的本体半长/焊盘上下跨度/理想y/连接数，并分析列容量。"""
import json, re, collections

ROOT = 'D:/Document/tempPrj/74Series-CNN'
b = json.load(open(ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json', encoding='utf-8'))
comps = b['comps']
Us = [c for c in comps if c['des'].startswith('U')]
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
j = next(c for c in comps if c['des'].startswith('J'))

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def pr(p):
    pa = p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}

# U 之间的共享网络强度
unets = {}
for c in Us:
    unets[c['des']] = set(p['net'] for p in c['pins'] if p['net'] and (p['net'] or '').upper() not in SKIP)

info = {}
print('des       x      y    halfL  padUp padDn  idealY   jN  connU  fp')
for c in sorted(Us, key=lambda c:c['des']):
    L,W = fpLW(c['fp']); half=L/2
    rs=[pr(p) for p in c['pins']]
    pup=max(p['y']+r for p,r in zip(c['pins'],rs))-c['y']
    pdn=c['y']-min(p['y']-r for p,r in zip(c['pins'],rs))
    jn=set(unets[c['des']]&set(net_y))
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else None
    connU=sum(1 for o in Us if o['des']!=c['des'] and (unets[c['des']]&unets[o['des']]))
    info[c['des']]=dict(x=c['x'],y=c['y'],half=half,pup=pup,pdn=pdn,ideal=ideal,jn=len(jn),connU=connU,fp=c['fp'],L=L)
    print(f"{c['des']:7s} {c['x']:6.0f} {c['y']:7.0f} {half:6.1f} {pup:6.1f} {pdn:5.1f} "
          f"{(round(ideal) if ideal is not None else -1):7d} {len(jn):3d} {connU:5d}  L={L:.0f}")

# 全局容量估算
AVAIL = 3228.3465 - 2*11.8
print(f'\n列可用焊盘高度 AVAIL = {AVAIL:.1f} mil (板高3228.35 - 2*11.8)')
tot_half=sum(v['half'] for v in info.values()); print('Σhalf(本体半长) =',round(tot_half,1))
print('本体总长 ΣL =',round(tot_half*2,1))

# 理论: gap=0 时, 每列 occupancy = half_top+2*half_mid+half_bot + pup_top+pdn_bot
# 最优端点选长芯片. 粗略按8列(3+4*7)
print('\n按类型统计:')
byL=collections.Counter(round(v['L']) for v in info.values())
for L,n in sorted(byL.items()):
    ex=next(v for v in info.values() if round(v['L'])==L)
    print(f'  L={L:5d} n={n:2d} half={ex["half"]:.1f} pup={ex["pup"]:.1f} pdn={ex["pdn"]:.1f}')

# 保存测量数据供优化器使用
json.dump(info, open(ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_measure.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nmeasured -> _measure.json')
