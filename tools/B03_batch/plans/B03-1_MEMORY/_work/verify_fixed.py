#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""固定对象核对：board.json(基线) vs sim_dump.json(新布局)
逐项比对 J/LED/Q/R/RP 的 x/y/rot/layer/fp/pins/net 与板框 polygon；
并从 sim_dump 实测每列相邻 U 的本体间隙(逐片解析 footprint L)。
"""
import json, re

BASE='tools/B03_batch/data/B03-1_MEMORY_board.json'
SIM='tools/B03_batch/plans/B03-1_MEMORY/sim_dump.json'
b=json.load(open(BASE,encoding='utf-8'))
s=json.load(open(SIM,encoding='utf-8'))

def key(c): return c['des']
bc={key(c):c for c in b['comps']}
sc={key(c):c for c in s['comps']}

fixed=[d for d in bc if d.startswith(('J','LED','Q','R','RP')) and not d.startswith('U')]
# 注意: R 前缀也会匹配 RP? RP 单独处理; 用显式集合更稳
fixed=sorted({d for d in bc if re.match(r'^(J|LED|Q|R|RP)',d) and not d.startswith('U')})

def pin_sig(p):
    return (round(float(p.get('x')),4), round(float(p.get('y')),4),
            p.get('net'), tuple(p.get('pad') or []),
            round(float(p.get('rot',p.get('rotation',0))),4))

diffs=[]
for d in fixed:
    a,bb=bc[d],sc[d]
    sig_a=(a['x'],a['y'],a['rot'],a.get('layer'),a.get('fp'),
           [pin_sig(p) for p in a['pins']])
    sig_b=(bb['x'],bb['y'],bb['rot'],bb.get('layer'),bb.get('fp'),
           [pin_sig(p) for p in bb['pins']])
    if sig_a!=sig_b:
        diffs.append((d,'DIFF',sig_a[:5],sig_b[:5]))
    for i,(pa,pb) in enumerate(zip(a['pins'],bb['pins'])):
        if pin_sig(pa)!=pin_sig(pb):
            diffs.append((d,f'pin{i}',pin_sig(pa),pin_sig(pb)))

# 板框 polygon
def outline_sig(dd):
    return [(o.get('layer'),tuple(o.get('polygon') or [])) for o in dd.get('outline',[])]
ob,os=outline_sig(b),outline_sig(s)
if ob!=os: diffs.append(('OUTLINE','DIFF',ob,os))

# allPads 总数
print('器件总数 base/sim:',len(b['comps']),len(s['comps']))
print('固定对象数(J/LED/Q/R/RP):',len(fixed))
print('J/LED/Q/R/RP 与板框逐项差异数:',len(diffs))
for x in diffs[:20]:print('  ',x)
print('板框 polygon base:',ob)
print('板框 polygon sim :',os)
print('allPads 数 base/sim:',len(b.get('allPads',[])),len(s.get('allPads',[])))

# ---- 列相邻 U 本体间隙(实测 sim_dump) ----
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else None
COLS=[('C1',['U4001','U4002']),('C2',['U4003','U4004']),
      ('C3',['U4006','U4007']),('C4',['U4034','U4027','U4028']),('C5',['U4020'])]
print('\n=== 每列相邻 U 本体间隙(实测 sim_dump, rot=90 -> 本体长沿 y) ===')
for cn,order in COLS:
    for i in range(1,len(order)):
        u,d=order[i-1],order[i]
        cu,cd=sc[u],sc[d]
        gap=abs(float(cu['y'])-float(cd['y']))-(fpL(cu['fp'])+fpL(cd['fp']))/2.0
        print(f'  {cn} {u}(y{float(cu["y"]):.1f},x{float(cu["x"]):.1f}) <-> {d}(y{float(cd["y"]):.1f},x{float(cd["x"]):.1f}): 本体间隙={gap:.2f} mil')

# ---- 异层保守：U 焊盘 x 范围是否落入背面SMD带 x3300~3570 ----
print('\n=== 异层保守检查(背面SMD带 x3300~3570 layer2) ===')
for d in sorted([x for x in sc if x.startswith('U')]):
    c=sc[d]
    xmax=max(p['x']+max(float(p['pad'][1]),float(p['pad'][2]))/2
             for p in c['pins'] if len(p.get('pad') or [])>=3)
    flag='落入带内!' if xmax>3300 else '安全(带外)'
    print(f'  {d:5s} x={float(c["x"]):.0f} 焊盘最大x={xmax:.1f} -> {flag}')
