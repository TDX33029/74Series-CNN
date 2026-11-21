#!/usr/bin/env python3
import json,re,collections
BASE='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
SIM='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/sim_dump.json'
LAY='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/layout.json'
b=json.load(open(BASE,encoding='utf-8'));s=json.load(open(SIM,encoding='utf-8'));lay=json.load(open(LAY,encoding='utf-8'))
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def along_y(c):
    L,W=fpLW(c['fp'])
    return L if abs(c['rot'])%180==90 else W
Us=[c for c in s['comps'] if c['des'].startswith('U')]
# 按 x 容差 80 分组
groups=[]
for c in sorted(Us,key=lambda c:c['x']):
    if groups and abs(c['x']-sum(g['x'] for g in groups[-1])/len(groups[-1]))<=80:
        groups[-1].append(c)
    else:groups.append([c])
print('=== 每列相邻 U 本体间隙（新值，沿y本体尺寸按rot解析） ===')
allg=[]
for g in groups:
    g=sorted(g,key=lambda c:c['y'])
    cx=sum(c['x'] for c in g)/len(g)
    print('  列 x≈%d (%d片, 方向=%s):'%(cx,len(g),'竖' if abs(g[0]['rot'])%180==90 else '横'))
    for i in range(len(g)-1):
        a,bb=g[i],g[i+1]
        gap=abs(a['y']-bb['y'])-(along_y(a)+along_y(bb))/2
        allg.append(gap)
        print('    %s(y=%.1f)<->%s(y=%.1f): %.2f mil'%(a['des'],a['y'],bb['des'],bb['y'],gap))
print('  --- 相邻间隙: min=%.2f max=%.2f mil, 0紧贴数=%d'%(min(allg),max(allg),sum(1 for x in allg if abs(x)<0.1)))
