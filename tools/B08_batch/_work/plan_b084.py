#!/usr/bin/env python3
"""B08-4_FC1 完整阶段A+B 离线布局规划器（纯离线，不碰 EDA）。"""
import json, re, math, random, sys
from collections import defaultdict, Counter

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
OUT='tools/B08_batch/plans/B08-4_FC1/layout.json'
EDGE=11.8

b=json.load(open(BOARD,encoding='utf-8'))
comps=b['comps']; cm={c['des']:c for c in comps}

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800.0

def prad(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

def half90(c):
    hx=hy=0.0
    for p in c['pins']:
        dx=float(p['x'])-float(c['x']); dy=float(p['y'])-float(c['y'])
        r=prad(p)
        hx=max(hx,abs(dy)+r); hy=max(hy,abs(dx)+r)
    return hx,hy

X0,YT,W,H=[float(v) for v in b['outline'][0]['polygon'][1:5]]
Y0=-H

# ---------- U ----------
Us=[c for c in comps if c['des'].startswith('U')]
J=[c for c in comps if c['des'].startswith('J')][0]
jnet=defaultdict(list)
for p in J['pins']:
    if p.get('net'): jnet[p['net']].append(float(p['y']))
jy={n:sum(v)/len(v) for n,v in jnet.items()}

uinfo={}
for c in Us:
    d=c['des']
    nets=set(p.get('net') for p in c['pins'] if p.get('net'))
    hits=[jy[n] for n in nets if n in jy]
    ideal=sum(hits)/len(hits) if hits else -2000.0
    uinfo[d]={'L':fpL(c['fp']),'nJ':len(hits),'ideal':ideal,
              'hx':half90(c)[0],'hy':half90(c)[1],'nets':nets}
# 强连接 net
net2u=defaultdict(set)
for c in Us:
    for n in uinfo[c['des']]['nets']: net2u[n].add(c['des'])
SH=Counter()
for n,s in net2u.items():
    if n in ('GND','+5V','CLK','+VLED') or len(s)<2: continue
    ss=sorted(s)
    for i in range(len(ss)):
        for j in range(i+1,len(ss)): SH[(ss[i],ss[j])]+=1
SH={k:v for k,v in SH.items() if v>=3}

# 列: 14 列, x=350 起, 间距 220; 容 2~3 片/列
NX=14; XSTART=350.0; STEP=220.0
XS=[XSTART+i*STEP for i in range(NX)]
CAP=[2]*NX
for i in range(4): CAP[i]=3   # 12 个 3 位余下 19 位需再分配
# 总容量 14*2=28, 需 31 -> 3 列设 3
CAP=[2]*NX
for i in (0,4,8): CAP[i]=3
assert sum(CAP)==31

def fit_col(order,gap):
    ys=[0.0]
    for i in range(1,len(order)):
        ys.append(ys[-1]-(uinfo[order[i-1]]['L']+uinfo[order[i]]['L'])/2-gap)
    top=-EDGE-uinfo[order[0]]['hy']; bot=Y0+EDGE+uinfo[order[-1]]['hy']
    if top-bot < ys[0]-ys[-1]-1e-6: return None
    off=top-(top-bot-(ys[0]-ys[-1]))/2
    return [off+y for y in ys]

def place(order):
    for g in (12,11,10,9,8,7,6,5,4):
        ys=fit_col(order,g)
        if ys is not None: return g,ys
    return None,None

def cost(assign):
    c1=c2=0.0; pos={}
    for ci,col in enumerate(assign):
        for d in col: pos[d]=(ci,0); c1+=uinfo[d]['nJ']*ci*3.0
    for (a,bb),w in SH.items():
        if a in pos and bb in pos:
            c2+=w*abs(pos[a][0]-pos[bb][0])
    return c1+c2

def valid(assign):
    for col in assign:
        if place(sorted(col,key=lambda d:-uinfo[d]['ideal']))[1] is None: return False
    return True

# 初始: 按 nJ 降序, 高连接靠左
order=sorted(Us,key=lambda c:(-uinfo[c['des']]['nJ'],-uinfo[c['des']]['ideal']))
init=[[] for _ in range(NX)]; idx=0
for ci,n in enumerate(CAP):
    for _ in range(n): init[ci].append(order[idx]['des']); idx+=1

random.seed(20261121)
best=[list(c) for c in init]; bestc=cost(best)
assert valid(best),'initial invalid'
cur=[list(c) for c in init]; curc=bestc
T0,T1=300.0,0.5; iters=60000
for it in range(iters):
    T=T0*(T1/T0)**(it/iters)
    a=random.randrange(NX); bb=random.randrange(NX)
    if a==bb or not cur[a] or len(cur[bb])>=CAP[bb]: continue
    na=[list(c) for c in cur]
    x=na[a].pop(random.randrange(len(na[a])))
    na[bb].insert(random.randrange(len(na[bb])+1),x)
    if not valid(na): continue
    nc=cost(na)
    if nc<curc or random.random()<math.exp((curc-nc)/T):
        cur,curc=na,nc
        if nc<bestc: best,bestc=na,nc

layout={}; col_report=[]
for ci,col in enumerate(best):
    o=sorted(col,key=lambda d:-uinfo[d]['ideal'])
    g,ys=place(o); assert ys is not None
    gaps=[ys[i-1]-ys[i]-(uinfo[o[i-1]]['L']+uinfo[o[i]]['L'])/2 for i in range(1,len(o))]
    for d,y in zip(o,ys): layout[d]={'x':XS[ci],'y':round(y,2),'rot':90,'layer':1}
    col_report.append((XS[ci],o,g,gaps))

# ---------- LED / Q / R / RP ----------
DATA=['LED_ADD_SEL0','LED_BYTE_LAST','LED_BYTE_LAST_LO_N','LED_DATA1','LED_DATA3',
      'LED_FC1_ACC19','LED_FC1_ACC21','LED_INDEX399_HI_N','LED_INDEX_LAST',
      'LED_INDEX_PE_N','LED_MAC_EN']
CTRL=['LED_FC1_BUSY_N','LED_FC1_MEM_NCE_B','LED_FC1_MEM_NCE_IN','LED_FC1_MEM_NCE_MC',
      'LED_FC1_MEM_NCE_OUT','LED_FC1_MEM_NCE_Q','LED_FC1_MEM_NCE_W','LED_MEM_STAT_NCE',
      'LED_NEURON_EN']
assert set(DATA+CTRL+['LEDP1'])==set(c['des'] for c in comps if c['des'].startswith('LED'))
LEDX=3845.5; QX=3535.0; RVX=3455.0; RSX=3620.0; RPX=3535.0
led_y={}; y=-560.0
for d in sorted(DATA): led_y[d]=y; y-=122
y-=70  # 122 -> 192 跨组
for d in sorted(CTRL): led_y[d]=y; y-=122
y-=70
led_y['LEDP1']=y
assert abs(led_y['LEDP1']+3140.0)<0.01
for d,yv in led_y.items(): layout[d]={'x':LEDX,'y':yv,'rot':0,'layer':1}

net2comp=defaultdict(set)
for c in comps:
    for p in c['pins']:
        if p.get('net'): net2comp[p['net']].add(c['des'])
qs=[c['des'] for c in comps if c['des'].startswith('Q')]
rs=[c['des'] for c in comps if c['des'].startswith('R')]
usedQ=set(); usedR=set(); pairs=[]
for led in DATA+CTRL:
    lp=[p.get('net') for p in cm[led]['pins']]
    cand=[]
    for q in qs:
        if q in usedQ: continue
        qn=set(p.get('net') for p in cm[q]['pins'])
        ov=[n for n in lp if n and n in qn]
        if ov: cand.append((len(ov),q,ov))
    _,q,ov=max(cand); usedQ.add(q)
    qn=[p.get('net') for p in cm[q]['pins']]
    qsig=[n for n in qn if n and n!='GND' and n not in ov]
    assert len(qsig)==1,(q,qn,lp,ov)
    lother=[n for n in lp if n and n not in ov][0]
    def findR(n):
        for r in rs:
            if r not in usedR and any(p.get('net')==n for p in cm[r]['pins']):
                usedR.add(r); return r
    r_sig=findR(qsig[0]); r_v=findR(lother)
    assert r_sig and r_v
    yv=led_y[led]
    layout[q]={'x':QX,'y':yv,'rot':90,'layer':2}
    layout[r_v]={'x':RVX,'y':yv,'rot':90,'layer':2}
    layout[r_sig]={'x':RSX,'y':yv,'rot':90,'layer':2}
    pairs.append((led,q,r_v,r_sig,yv))
layout['RP1']={'x':RPX,'y':led_y['LEDP1'],'rot':90,'layer':2}
assert len(usedQ)==20 and len(usedR)==40

print('U cols:')
for x,o,g,gg in col_report:
    print(f' x={x:6.0f} n={len(o)} gap={g:4.1f} gaps={[round(v,1) for v in gg]} {" -> ".join(o)}')
print('cost',round(bestc,2),'entries',len(layout))
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'cols':[{'x':x,'order':o,'gap':g,'gaps':[round(v,2) for v in gg]} for x,o,g,gg in col_report],
           'pairs':pairs,'led_y':led_y,'cost':round(bestc,2)},
          open('tools/B08_batch/_work/b084_meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
