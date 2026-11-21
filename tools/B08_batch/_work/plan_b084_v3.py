#!/usr/bin/env python3
"""B08-4_FC1 完整阶段A+B 离线布局规划器 v3（冲突感知贪心, 纯离线）。"""
import json, re, math, sys
from collections import defaultdict

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
OUT='tools/B08_batch/plans/B08-4_FC1/layout.json'
EDGE=11.8; PADGAP=8.0

b=json.load(open(BOARD,encoding='utf-8'))
comps=b['comps']; cm={c['des']:c for c in comps}
X0,YT,W,H=[float(v) for v in b['outline'][0]['polygon'][1:5]]
Y0=-H; X1=X0+W; Y1=0.0

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800.0
def fpWd(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(2))*1000/25.4 if m else 250.0
def prad(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

# 旋转/平移后的焊盘: rot=90 -> (newrelx,newrely)=(-dy,dx); rot=0 -> (dx,dy)
def pads_at(c,x,y,rot):
    out=[]
    for p in c['pins']:
        dx=float(p['x'])-float(c['x']); dy=float(p['y'])-float(c['y'])
        if rot==90: rx,ry=-dy,dx
        elif rot==270: rx,ry=dy,-dx
        elif rot==180: rx,ry=-dx,-dy
        else: rx,ry=dx,dy
        out.append((x+rx,y+ry,prad(p),p.get('net') or '',c['des'],c.get('layer',1)))
    return out

def body_box(c,x,y,rot):
    L=fpL(c['fp']); Wd=fpWd(c['fp'])
    r=abs(rot)%180
    w,h=(Wd,L) if r==90 else (L,Wd)
    return (x-w/2,y-h/2,x+w/2,y+h/2,c.get('layer',1))

# ---------- 先构造 LED/Q/R/RP 的布局与焊盘 ----------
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
y-=70
for d in sorted(CTRL): led_y[d]=y; y-=122
y-=70
led_y['LEDP1']=y
lay_b={d:{'x':LEDX,'y':led_y[d],'rot':0,'layer':1} for d in led_y}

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
    assert len(qsig)==1
    lother=[n for n in lp if n and n not in ov][0]
    def findR(n):
        for r in rs:
            if r not in usedR and any(p.get('net')==n for p in cm[r]['pins']):
                usedR.add(r); return r
    r_s=findR(qsig[0]); r_v=findR(lother); assert r_s and r_v
    yv=led_y[led]
    lay_b[q]={'x':QX,'y':yv,'rot':90,'layer':2}
    lay_b[r_v]={'x':RVX,'y':yv,'rot':90,'layer':2}
    lay_b[r_s]={'x':RSX,'y':yv,'rot':90,'layer':2}
    pairs.append((led,q,r_v,r_s,yv))
lay_b['RP1']={'x':RPX,'y':led_y['LEDP1'],'rot':90,'layer':2}
assert len(usedQ)==20 and len(usedR)==40

# 已放置的固定对象(J) + 背面/LED 模块焊盘与本体
placed_pads=[]; placed_bodies=[]
for c in comps:
    d=c['des']
    if d in lay_b:
        v=lay_b[d]
        placed_pads+=pads_at(c,v['x'],v['y'],v['rot'])
        placed_bodies.append(body_box(c,v['x'],v['y'],v['rot']))
    elif d.startswith('J'):
        placed_pads+=pads_at(c,float(c['x']),float(c['y']),float(c['rot']))

def conflict(c,x,y,rot):
    # 越界
    for px,py,r,n,ds,ly in pads_at(c,x,y,rot):
        if px-r<X0+EDGE or px+r>X1-EDGE or py-r<Y0+EDGE or py+r>Y1-EDGE:
            return True
    nb=body_box(c,x,y,rot)
    for ob in placed_bodies:
        if ob[4]!=nb[4]: continue
        ox=min(ob[2],nb[2])-max(ob[0],nb[0]); oy=min(ob[3],nb[3])-max(ob[1],nb[1])
        if ox>0 and oy>0 and ox*oy>4: return True
    for px,py,r,n,ds,ly in pads_at(c,x,y,rot):
        for qx,qy,r2,n2,ds2,ly2 in placed_pads:
            if ds==ds2: continue
            dist=math.hypot(px-qx,py-qy)
            if ly==ly2:
                if n and n2 and n==n2: continue
                if dist-r-r2<PADGAP: return True
            else:
                if dist-r-r2<0.5: return True
    return False

# ---------- U 放置: 按列从左到右, 每列选一片 + 可行 y ----------
Us=[c for c in comps if c['des'].startswith('U')]
J=[c for c in comps if c['des'].startswith('J')][0]
jnet=defaultdict(list)
for p in J['pins']:
    if p.get('net'): jnet[p['net']].append(float(p['y']))
jy={n:sum(v)/len(v) for n,v in jnet.items()}
def ideal(c):
    nets=set(p.get('net') for p in c['pins'] if p.get('net'))
    hits=[jy[n] for n in nets if n in jy]
    return sum(hits)/len(hits) if hits else -2000.0, len(hits)

COLS=[380.0+i*95.0 for i in range(31)]
ys_grid=[-420.0-i*40.0 for i in range(68)]   # -420 .. -3100
rank={c['des']:i for i,c in enumerate(sorted(Us,key=lambda c:-ideal(c)[1]))}
remaining=set(c['des'] for c in Us)
assigned={}
for ci,x in enumerate(COLS):
    best=None
    for d in sorted(remaining,key=lambda d:rank[d]):
        c=cm[d]; iy,nj=ideal(c)
        for yy in ys_grid:
            if conflict(c,x,yy,90): continue
            score=abs(yy-iy)*1.0+rank[d]*1.5
            if best is None or score<best[0]: best=(score,d,yy)
    if best is None:
        print('DEBUG col',ci,'x',x,'placed',[(d,round(v[1])) for d,v in assigned.items()])
        for d in list(remaining)[:6]:
            c=cm[d]; ok=[yy for yy in ys_grid if not conflict(c,x,yy,90)]
            print('  ',d,'valid',len(ok),ok[:4],ok[-4:] if ok else '')
    assert best is not None, f'no place at col {ci} x={x}, remaining={len(remaining)}'
    _,d,yy=best
    assigned[d]=(x,yy,ci); remaining.discard(d)
    c=cm[d]
    placed_pads+=pads_at(c,x,yy,90)
    placed_bodies.append(body_box(c,x,yy,90))
assert not remaining

for d,v in assigned.items():
    lay_b[d]={'x':round(v[0],2),'y':round(v[1],2),'rot':90,'layer':1}

json.dump(lay_b,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
from collections import Counter
cc=Counter(round(v[1]) for v in assigned.values())
print('U placed:',len(assigned),'cols used:',len(set(v[2] for v in assigned.values())))
for ci in sorted(set(v[2] for v in assigned.values())):
    ds=[d for d,v in assigned.items() if v[2]==ci]
    ds.sort(key=lambda d:-assigned[d][1])
    print(f' x={COLS[ci]:6.0f}: '+' | '.join(f'{d}(y={assigned[d][1]:.0f},nJ={ideal(cm[d])[1]})' for d in ds))
json.dump({'pairs':pairs,'led_y':led_y,'u':{d:{'x':round(v[0],2),'y':round(v[1],2)} for d,v in assigned.items()}},
          open('tools/B08_batch/_work/b084_meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
