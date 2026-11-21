#!/usr/bin/env python3
"""B08-4_FC1 最终布局: 8 列(参考 B05-1), rot=90, 逐片解析本体, 理想 y 排序。"""
import json, re, math, sys
from collections import defaultdict

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
OUT='tools/B08_batch/plans/B08-4_FC1/layout.json'
b=json.load(open(BOARD,encoding='utf-8')); comps=b['comps']; cm={c['des']:c for c in comps}
Y0=-3228.3465; EDGE=11.8
COLS=[375.0,770.0,1184.3,1592.3,1989.3,2400.0,2817.8,3235.7]
CSIZES=[4,4,4,3,4,4,4,4]

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or ''); return float(m.group(1))*1000/25.4 if m else 800
def prad(p):
    pa=p.get('pad') or []; return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
def hy90(c):
    return max(abs(float(p['x'])-float(c['x']))+prad(p) for p in c['pins'])

J=[c for c in comps if c['des'].startswith('J')][0]
jn=defaultdict(list)
for p in J['pins']:
    if p.get('net'): jn[p['net']].append(float(p['y']))
jy={n:sum(v)/len(v) for n,v in jn.items()}
uinfo={}
for c in comps:
    if not c['des'].startswith('U'): continue
    d=c['des']; ns=set(p.get('net') for p in c['pins'] if p.get('net'))
    hits=[jy[n] for n in ns if n in jy]
    uinfo[d]={'L':fpL(c['fp']),'nJ':len(hits),'ideal':sum(hits)/len(hits) if hits else -2000.0,
              'hy':hy90(c),'big':fpL(c['fp'])>900}
    uinfo[d]['nets']=ns
net2u=defaultdict(set)
for d,v in uinfo.items():
    for n in v['nets']: net2u[n].add(d)
SH=defaultdict(int)
for n,s in net2u.items():
    if n in ('GND','+5V','CLK','+VLED') or len(s)<2: continue
    ss=sorted(s)
    for i in range(len(ss)):
        for j in range(i+1,len(ss)): SH[(ss[i],ss[j])]+=1

# 分配: 3 片列放大件; 其余按 nJ 降序, 强连接对优先同列
big=[d for d in uinfo if uinfo[d]['big']]
small=[d for d in uinfo if not uinfo[d]['big']]
big.sort(key=lambda d:-uinfo[d]['L'])
small.sort(key=lambda d:-uinfo[d]['nJ'])
assign=[[] for _ in range(8)]
assign[3]=big[:3]          # 3 片列: 3 大件
# 仅有的 2 片 DIP-14 (hy 最小) 用作含大件 4 片列的底端
d14=['U9143','U9145']
small_rest=[d for d in small if d not in d14]
assign[0]=[big[3],small_rest[0],small_rest[1],d14[0]]
assign[1]=[big[4],small_rest[2],small_rest[3],d14[1]]
assign[2]=[big[5],small_rest[4],small_rest[5],small_rest[6]]
ci=3
rest=small_rest[7:]
for d in rest:
    if ci==3: ci=4
    while ci<8 and len(assign[ci])>=CSIZES[ci]: ci+=1
    if ci>=8: ci=7
    assign[ci].append(d)

def place(order,gap):
    top=-EDGE-uinfo[order[0]]['hy']; bot=Y0+EDGE+uinfo[order[-1]]['hy']
    bspan=sum((uinfo[order[i-1]]['L']+uinfo[order[i]]['L'])/2 for i in range(1,len(order)))
    avail=top-bot
    g=min(gap,max(0.0,(avail-bspan)/max(1,len(order)-1)))
    ys=[0.0]
    for i in range(1,len(order)): ys.append(ys[-1]-(uinfo[order[i-1]]['L']+uinfo[order[i]]['L'])/2-g)
    off=(top+bot)/2-(ys[0]+ys[-1])/2
    return [off+v for v in ys]

layout={}; colrep=[]
for ci,col in enumerate(assign):
    o=sorted(col,key=lambda d:-uinfo[d]['ideal'])
    ys=place(o,5.0 if ci in (0,1) else 8.0)
    gaps=[ys[i-1]-ys[i]-(uinfo[o[i-1]]['L']+uinfo[o[i]]['L'])/2 for i in range(1,len(o))]
    for d,y in zip(o,ys): layout[d]={'x':COLS[ci],'y':round(y,2),'rot':90,'layer':1}
    colrep.append((COLS[ci],o,gaps,ys))

# LED/Q/R/RP
DATA=['LED_ADD_SEL0','LED_BYTE_LAST','LED_BYTE_LAST_LO_N','LED_DATA1','LED_DATA3',
      'LED_FC1_ACC19','LED_FC1_ACC21','LED_INDEX399_HI_N','LED_INDEX_LAST',
      'LED_INDEX_PE_N','LED_MAC_EN']
CTRL=['LED_FC1_BUSY_N','LED_FC1_MEM_NCE_B','LED_FC1_MEM_NCE_IN','LED_FC1_MEM_NCE_MC',
      'LED_FC1_MEM_NCE_OUT','LED_FC1_MEM_NCE_Q','LED_FC1_MEM_NCE_W','LED_MEM_STAT_NCE',
      'LED_NEURON_EN']
led_y={}; y=-560.0
for d in sorted(DATA): led_y[d]=y; y-=122
y-=70
for d in sorted(CTRL): led_y[d]=y; y-=122
y-=70; led_y['LEDP1']=y
for d,yy in led_y.items(): layout[d]={'x':3845.5,'y':yy,'rot':0,'layer':1}
qs=[c['des'] for c in comps if c['des'].startswith('Q')]
rs=[c['des'] for c in comps if c['des'].startswith('R')]
uq=set(); ur=set(); pairs=[]
for led in DATA+CTRL:
    lp=[p.get('net') for p in cm[led]['pins']]
    cand=[]
    for q in qs:
        if q in uq: continue
        qn=set(p.get('net') for p in cm[q]['pins'])
        ov=[n for n in lp if n and n in qn]
        if ov: cand.append((len(ov),q,ov))
    _,q,ov=max(cand); uq.add(q)
    qn=[p.get('net') for p in cm[q]['pins']]
    qsig=[n for n in qn if n and n!='GND' and n not in ov]; assert len(qsig)==1
    lo=[n for n in lp if n and n not in ov][0]
    def fR(n):
        for r in rs:
            if r not in ur and any(p.get('net')==n for p in cm[r]['pins']): ur.add(r); return r
    r1=fR(qsig[0]); r2=fR(lo); assert r1 and r2
    yy=led_y[led]
    layout[q]={'x':3535.0,'y':yy,'rot':90,'layer':2}
    layout[r2]={'x':3455.0,'y':yy,'rot':90,'layer':2}
    layout[r1]={'x':3620.0,'y':yy,'rot':90,'layer':2}
    pairs.append((led,q,r2,r1,yy))
layout['RP1']={'x':3535.0,'y':led_y['LEDP1'],'rot':90,'layer':2}

json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('entries',len(layout))
for x,o,g,ys in colrep: print(f'x={x:7.1f} n={len(o)} gaps={[round(v,1) for v in g]} {" -> ".join(o)}')
json.dump({'cols':[{'x':x,'order':o,'gaps':[round(v,2) for v in g],'ys':ys} for x,o,g,ys in colrep],
           'pairs':pairs,'led_y':led_y},
          open('tools/B08_batch/_work/b084_meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
