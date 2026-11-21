#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对固定对象0变动 + 列间隙 + 异层 + 设备统计。"""
import json,re,collections,math
ROOT=r'D:/Document/tempPrj/74Series-CNN'
B=json.load(open(ROOT+'/tools/B06_batch/data/B06-4_CONV2_board.json',encoding='utf-8'))
S=json.load(open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/sim_dump.json',encoding='utf-8'))
LAY=json.load(open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json',encoding='utf-8'))
def fpLW(fp):
 m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
 return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

# 1 板框
print('=== 板框 ===')
bo=B['outline'][0]['polygon'];so=S['outline'][0]['polygon']
print('原',bo,'新',so,'一致' if bo==so else '变动!')

# 2 固定对象 J/LED/Q/R/RP
print('\n=== 固定对象逐项核对(J/LED/Q/R/RP) ===')
def key(c):return (round(c['x'],3),round(c['y'],3),round(c.get('rot',0),3),c.get('layer'))
Bc={c['des']:c for c in B['comps']}
Sc={c['des']:c for c in S['comps']}
fixed=[d for d in Bc if not d.startswith('U')]
changed=[]
for d in fixed:
    if d not in Sc: changed.append((d,'缺失'));continue
    if key(Bc[d])!=key(Sc[d]):changed.append((d,key(Bc[d]),key(Sc[d])))
    # 焊盘
    bp=[(round(p['x'],2),round(p['y'],2)) for p in Bc[d].get('pins',[])]
    sp=[(round(p['x'],2),round(p['y'],2)) for p in Sc[d].get('pins',[])]
    if bp!=sp:changed.append((d,'焊盘变动'))
print('固定对象数:',len(fixed),'变动数:',len(changed))
for c in changed[:20]:print('  ',c)
cnt=collections.Counter('J' if d.startswith('J') else 'LED' if d.startswith('LED') else 'Q' if d.startswith('Q') else 'RP' if d.startswith('RP') else 'R' for d in fixed)
print('分类:',dict(cnt))

# 3 设备总数/焊盘
print('\n=== 规模 ===')
print('comps:',len(B['comps']),'allPads:',len(B.get('allPads',[])))

# 4 列间隙(按x聚类 |dx|<260)
U={c['des']:c for c in S['comps'] if c['des'].startswith('U')}
items=[]
for d,c in U.items():
 L,W=fpLW(c['fp']);rot=abs(int(c.get('rot',0)))%180
 hy=L/2 if rot==90 else W/2
 items.append((c['x'],c['y'],d,hy))
# 按x排序聚类
items.sort()
groups=[];g=[]
for it in items:
    if g and it[0]-g[-1][0]>260:
        groups.append(g);g=[]
    g.append(it)
if g:groups.append(g)
print('\n=== 每列相邻本体间隙(按x聚类, 上->下) ===')
allgaps=[]
for g in groups:
    g.sort(key=lambda t:-t[1])
    cx=sum(t[0] for t in g)/len(g)
    seg=[];gs=[]
    for a,b in zip(g,g[1:]):
        gap=abs(a[1]-b[1])-(a[3]+b[3]);gs.append(gap)
        seg.append(f'{a[2]}/{b[2]}={gap:.1f}')
    allgaps+=gs
    print(f'  x~{cx:5.0f} ({len(g)}片): '+' '.join(seg))
print(f'\n列数={len(groups)}, 相邻对={len(allgaps)}, 最小间隙={min(allgaps) if allgaps else 0:.1f}, 0紧贴数={sum(1 for x in allgaps if abs(x)<0.5)}')

# 5 异层带检查(U焊盘落背面带)
print('\n=== 异层(背面SMD带 x3540~3845 y-3146~-566) ===')
band=0
for d,c in U.items():
 for p in c['pins']:
  if 3540<=p['x']<=3845 and -3146<=p['y']<=-566:
   band+=1;break
print('压带的U片数:',band)

# 6 rot统计
print('\n=== U rot统计 ===',dict(collections.Counter(c['rot'] for c in U.values())))
