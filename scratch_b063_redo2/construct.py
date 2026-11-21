#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做: 11列互补相位构造布局(纯离线)。
相邻列y相位差>=86mil(远大于焊盘100mil节距导致的50mil对齐上限),
使跨列焊盘永不近距离对齐; 所有列x<=3160, 远避背面SMD带。
"""
import json, re
ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
b=json.load(open(BOARD,encoding='utf-8'))
C={c['des']:c for c in b['comps'] if c.get('des')}
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def geom(d):
    c=C[d];L,W=fpLW(c['fp']);pu=pd=0
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        dy=p['y']-c['y'];pu=max(pu,dy+r);pd=max(pd,-dy+r)
    return L/2,pu,pd

# 按类型归类
byt={}
for d in C:
    if not d.startswith('U'):continue
    fp=C[d]['fp']
    if 'PDIP-20_L25.9' in fp:byt.setdefault('F',[]).append(d)
    elif 'PDIP-20_L25.4' in fp:byt.setdefault('E',[]).append(d)
    elif 'DIP-16_L19.8' in fp:byt.setdefault('B',[]).append(d)
    elif 'DIP-16_L20.4' in fp:byt.setdefault('A',[]).append(d)
    elif 'PDIP-14_L19.3' in fp:byt.setdefault('C',[]).append(d)
    elif 'DIP-14_L19.2' in fp:byt.setdefault('D',[]).append(d)
    else:print('未知',d,fp)
for k in byt:byt[k].sort()
print({k:len(v) for k,v in byt.items()})

# (类型,数量,相位) 11列; 相邻列相位差>=86
plan=[
 ('A',4,0),('F',3,-86),('A',3,-350),('E',3,-107),('A',3,-350),
 ('ED',1,0),('C',3,-350),('C',2,0),('B',3,-350),('B',3,0),('B',2,-350),
]
# 分组检查数量
need={k:0 for k in byt}
for t,n,_ in plan:
    if t=='ED':need['E']+=1;need['D']+=1
    elif t=='CB':need['C']+=1;need['B']+=1
    else:need[t]+=n
print('need',need,'actual',{k:len(v) for k,v in byt.items()})
assert need=={k:len(v) for k,v in byt.items()},'分配数量不符'

pool={k:list(v) for k,v in byt.items()}
X0=380.0;DX=278.0
PTOP=-11.8;AVAIL=3228.3465-2*11.8
layout={}
report=[]
for ci,(t,n,shift) in enumerate(plan):
    x=X0+ci*DX
    if t=='ED': seq=[pool['E'].pop(0),pool['D'].pop(0)]
    elif t=='CB': seq=[pool['C'].pop(0),pool['B'].pop(0)]
    else: seq=[pool[t].pop(0) for _ in range(n)]
    n=len(seq)
    gs=[geom(d) for d in seq]
    base=sum(g[0] for g in gs)
    TARGET=10.0
    need_h=base+(n-1)*TARGET+gs[0][1]+gs[-1][2]
    g=TARGET if need_h<=AVAIL else (AVAIL-base-gs[0][1]-gs[-1][2])/(n-1)
    y=PTOP-gs[0][1]+shift
    ys=[]
    for k,d in enumerate(seq):
        if k>0:y-=(gs[k-1][0]+gs[k][0]+g)
        ys.append(y)
    top=ys[0]+gs[0][1];bot=ys[-1]-gs[-1][2]
    report.append((ci,x,t,seq,round(g,2),shift,round(top,1),round(bot,1)))
    for d,yv in zip(seq,ys):
        layout[d]={'x':round(x,2),'y':round(yv,2),'rot':90,'layer':1}
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
for r in report:print('列%d x=%.0f %s n=%d gap=%.2f shift=%+.0f padY=[%.0f,%.0f]'%(r[0],r[1],r[2],len(r[3]),r[4],r[5],r[6],r[7]),r[3])
print('wrote',OUT,'entries',len(layout))
