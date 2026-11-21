#!/usr/bin/env python3
"""B08-4_FC1 阶段A+B 规划 v6: 结构化列/带回溯搜索, 精确冲突判定。"""
import json, re, math, sys
from collections import defaultdict

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
OUT='tools/B08_batch/plans/B08-4_FC1/layout.json'
EDGE=11.8; GAP=6.2
b=json.load(open(BOARD,encoding='utf-8')); comps=b['comps']; cm={c['des']:c for c in comps}
X0,YT,W,H=[float(v) for v in b['outline'][0]['polygon'][1:5]]
Y0=-H; X1=X0+W; Y1=0.0

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or ''); return float(m.group(1))*1000/25.4 if m else 800
def fpWd(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or ''); return float(m.group(2))*1000/25.4 if m else 250
def prad(p):
    pa=p.get('pad') or []; return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
def pads_at(c,x,y,rot):
    out=[]
    for p in c['pins']:
        dx=float(p['x'])-float(c['x']); dy=float(p['y'])-float(c['y'])
        if rot==90: rx,ry=-dy,dx
        else: rx,ry=dx,dy
        out.append((x+rx,y+ry,prad(p),p.get('net') or '',c['des'],c.get('layer',1)))
    return out
def body_box(c,x,y,rot):
    L=fpL(c['fp']); Wd=fpWd(c['fp']); r=abs(rot)%180
    w,h=(Wd,L) if r==90 else (L,Wd)
    return (x-w/2,y-h/2,x+w/2,y+h/2,c.get('layer',1))

# LED/Q/R/RP (与样板一致)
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
y-=70
led_y['LEDP1']=y
lay={d:{'x':3845.5,'y':led_y[d],'rot':0,'layer':1} for d in led_y}
qs=[c['des'] for c in comps if c['des'].startswith('Q')]
rs=[c['des'] for c in comps if c['des'].startswith('R')]
uq=set(); ur=set(); pairs=[]
for led in DATA+CTRL:
    lp=[p.get('net') for p in cm[led]['pins']]
    cand=[(len([n for n in lp if n and n in set(p.get('net') for p in cm[q]['pins'])]),q) for q in qs if q not in uq]
    ovn=[x for x in cand if x[0]>0]
    _,q=max(ovn); uq.add(q)
    qn=[p.get('net') for p in cm[q]['pins']]
    ov=[n for n in lp if n in qn]
    qsig=[n for n in qn if n and n!='GND' and n not in ov]; assert len(qsig)==1
    lo=[n for n in lp if n and n not in ov][0]
    def fR(n):
        for r in rs:
            if r not in ur and any(p.get('net')==n for p in cm[r]['pins']): ur.add(r); return r
    r1=fR(qsig[0]); r2=fR(lo); assert r1 and r2
    yy=led_y[led]
    lay[q]={'x':3535.0,'y':yy,'rot':90,'layer':2}
    lay[r2]={'x':3455.0,'y':yy,'rot':90,'layer':2}
    lay[r1]={'x':3620.0,'y':yy,'rot':90,'layer':2}
    pairs.append((led,q,r2,r1,yy))
lay['RP1']={'x':3535.0,'y':led_y['LEDP1'],'rot':90,'layer':2}

pp=[]; pb=[]
for c in comps:
    d=c['des']
    if d in lay:
        v=lay[d]; pp+=pads_at(c,v['x'],v['y'],v['rot']); pb.append(body_box(c,v['x'],v['y'],v['rot']))
    elif d.startswith('J'):
        pp+=pads_at(c,float(c['x']),float(c['y']),float(c['rot']))
def conflict(c,x,y,ep,eb):
    for px,py,r,n,ds,ly in pads_at(c,x,y,90):
        if px-r<X0+EDGE or px+r>X1-EDGE or py-r<Y0+EDGE or py+r>Y1-EDGE: return True
    nb=body_box(c,x,y,90)
    for ob in pb+eb:
        if ob[4]!=nb[4]: continue
        ox=min(ob[2],nb[2])-max(ob[0],nb[0]); oy=min(ob[3],nb[3])-max(ob[1],nb[1])
        if ox>0 and oy>0 and ox*oy>4: return True
    for px,py,r,n,ds,ly in pads_at(c,x,y,90):
        for qx,qy,r2,n2,ds2,ly2 in pp+ep:
            if ds==ds2: continue
            dist=math.hypot(px-qx,py-qy)
            if ly==ly2:
                if n and n2 and n==n2: continue
                if dist-r-r2<GAP: return True
            elif dist-r-r2<0.0: return True
    return False

J=[c for c in comps if c['des'].startswith('J')][0]
jn=defaultdict(list)
for p in J['pins']:
    if p.get('net'): jn[p['net']].append(float(p['y']))
jy={n:sum(v)/len(v) for n,v in jn.items()}
def ideal(c):
    ns=set(p.get('net') for p in c['pins'] if p.get('net'))
    h=[jy[n] for n in ns if n in jy]
    return (sum(h)/len(h) if h else -2000.0),len(h)

Us=[c for c in comps if c['des'].startswith('U')]
# 候选槽: 15 列 (x=400..3180, 间距~198.5) x 4 带 (y=-450,-1280,-2110,-2800)
COLS=[400.0+i*198.5 for i in range(15)]
BANDS=[-450.0,-1280.0,-2110.0,-2800.0]
# 大件优先, 同尺寸 nJ 多优先
order=sorted(Us,key=lambda c:(-fpL(c['fp']),-ideal(c)[1]))

nodes=[0]; solution=[None]
def dfs(k,assign,ep,eb):
    nodes[0]+=1
    if nodes[0]>400000: return False
    if k==len(order): solution[0]=dict(assign); return True
    c=order[k]; iy,nj=ideal(c)
    # 候选: 遍历所有槽, 按靠近理想 y + 列靠左排序
    cands=[]
    for ci,x in enumerate(COLS):
        for bi,yb in enumerate(BANDS):
            for dy in (0,-30,30,-60,60):
                yy=yb+dy
                if conflict(c,x,yy,ep,eb): continue
                score=abs(yy-iy)*0.5+ci*8.0+abs(dy)*0.2
                cands.append((score,ci,x,yy))
    cands.sort()
    for _,ci,x,yy in cands[:24]:
        assign[c['des']]=(x,yy,ci)
        nep=ep+pads_at(c,x,yy,90); neb=eb+[body_box(c,x,yy,90)]
        if dfs(k+1,assign,nep,neb): return True
        del assign[c['des']]
    return False

ok=dfs(0,{},[],[])
print('dfs ok',ok,'nodes',nodes[0])
if ok:
    assign=solution[0]
    for d,(x,yy,ci) in assign.items(): lay[d]={'x':round(x,2),'y':round(yy,2),'rot':90,'layer':1}
else:
    print('FAILED, no full solution')
for d,v in lay.items():
    if d.startswith('U'): pass
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'pairs':pairs,'led_y':led_y,'ok':ok,
           'u':{d:{'x':round(v[0],2),'y':round(v[1],2)} for d,v in (solution[0] or {}).items()}},
          open('tools/B08_batch/_work/b084_meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
