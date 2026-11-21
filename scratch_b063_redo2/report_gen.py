#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B06-3_CONV2 阶段2重做报告数据(纯离线):
固定对象逐项比对 / 每列相邻本体间隙 / TH-SMD最小间隙 / pin_deviation与wire_span新旧对比。
"""
import json,math,re,subprocess,collections,os
ROOT='D:/Document/tempPrj/74Series-CNN'
BD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
PL=ROOT+'/tools/B06_batch/plans/B06-3_CONV2'
DUMP=PL+'/sim_dump.json'
LAY=PL+'/layout.json'
b=json.load(open(BD,encoding='utf-8'));d=json.load(open(DUMP,encoding='utf-8'))
lay=json.load(open(LAY,encoding='utf-8'))
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
CB={c['des']:c for c in b['comps']};CD={c['des']:c for c in d['comps']}
lines=[]
def p(s=''):lines.append(str(s));print(s)

p('## 固定对象核对 (board.json vs sim_dump.json)')
# 板框
ob=next(o for o in b['outline'] if o.get('polygon') and o['polygon'][0]=='R')
od=next(o for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
p(f"板框 polygon: {ob['polygon']} -> {od['polygon']} ; 一致={ob['polygon']==od['polygon']}")
# 固定对象
fix=[k for k in CB if not k.startswith('U')]
diff=[]
for k in fix:
    a,bb=CB[k],CD[k]
    if (a['x'],a['y'],a['rot'],a['layer'])!=(bb['x'],bb['y'],bb['rot'],bb['layer']):diff.append((k,'attr'))
    pa=[(round(q['x'],2),round(q['y'],2),q.get('net')) for q in a.get('pins',[])]
    pb=[(round(q['x'],2),round(q['y'],2),q.get('net')) for q in bb.get('pins',[])]
    if pa!=pb:diff.append((k,'pins'))
cnt=collections.Counter(k[0][0] for k in fix)
p(f"固定对象数={len(fix)} 分类={dict(cnt)} 变动数={len(diff)} {diff[:10]}")
p(f"器件总数 {len(b['comps'])}->{len(d['comps'])} ; 焊盘总数 {len(b.get('allPads',[]))}->{len(d.get('allPads',[]))}")
p(f"layout.json 仅含U片数={len(lay)} ; 全部以U开头={all(k.startswith('U') for k in lay)}")

p('')
p('## 每列相邻本体间隙 (x相近聚类, 列内按y排序)')
comps=[c for c in d['comps'] if c['des'].startswith('U')]
byname={c['des']:c for c in comps}
# 聚类: 按x排序, gap>180mil视为新列
ss=sorted(comps,key=lambda c:c['x'])
groups=[];cur=[ss[0]]
for c in ss[1:]:
    if c['x']-cur[-1]['x']<=180:cur.append(c)
    else:groups.append(cur);cur=[c]
groups.append(cur)
ming=1e9;pairs=[]
for g in groups:
    g.sort(key=lambda c:-c['y'])
    gaps=[]
    for a,bb in zip(g,g[1:]):
        La=fpLW(a['fp'])[0];Lb=fpLW(bb['fp'])[0]
        gap=(a['y']-bb['y'])-(La+Lb)/2
        gaps.append(f"{a['des']}/{bb['des']}={gap:.1f}")
        ming=min(ming,gap);pairs.append((gap,a['des'],bb['des']))
    p(f"列 x≈{sum(c['x'] for c in g)/len(g):.0f} n={len(g)}: {', '.join(gaps) if gaps else '单芯片(无同列相邻)'}")
p(f'同列相邻对={len(pairs)} 最小间隙={ming:.1f} 最大={max(x[0] for x in pairs):.1f} 零紧贴(<0.5)数={sum(1 for x in pairs if x[0]<0.5)}')

p('')
p('## TH-SMD 最小间隙 (U层1 vs Q/R/RP层2)')
pads=[]
for c in d['comps']:
    for q in c.get('pins',[]):
        pa=q.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((float(q['x']),float(q['y']),r,q.get('net') or '',c['des'],c.get('layer')))
th=[q for q in pads if q[5]==1 and q[4].startswith('U')]
smd=[q for q in pads if q[5]==2 and q[4].startswith(('Q','R'))]
best=[]
for a in th:
    for bb in smd:
        if a[3] and bb[3] and a[3]==bb[3]:continue
        best.append((math.hypot(a[0]-bb[0],a[1]-bb[1])-a[2]-bb[2],a[4],bb[4]))
best.sort()
p(f'TH-SMD xy外沿最小间隙={best[0][0]:.2f} ({best[0][1]}<->{best[0][2]}) ; 真实重叠(gap<0)数={sum(1 for x in best if x[0]<0)}')
p(f'gap<25mil对数={sum(1 for x in best if x[0]<25)}')

open(ROOT+'/scratch_b063_redo2/report_data.txt','w',encoding='utf-8').write('\n'.join(lines)+'\n')
print('\nwrote report_data.txt')
