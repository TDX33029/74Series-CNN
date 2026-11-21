#!/usr/bin/env python3
"""B08-4_FC1 阶段A+B 规划 v4: 借用 B06-3 实测可行的 (x,y) 位置模板, 按封装尺寸匹配映射。"""
import json, re, math, random
from collections import defaultdict

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
TEMP='tools/B06_batch/applied/B06-3_CONV2_after.json'
OUT='tools/B08_batch/plans/B08-4_FC1/layout.json'
EDGE=11.8; GAP=8.0

b=json.load(open(BOARD,encoding='utf-8')); comps=b['comps']; cm={c['des']:c for c in comps}
t=json.load(open(TEMP,encoding='utf-8'))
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

# ---- LED/Q/R/RP ----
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
    cand=[]
    for q in qs:
        if q in uq: continue
        qn=set(p.get('net') for p in cm[q]['pins'])
        ov=[n for n in lp if n and n in qn]
        if ov: cand.append((len(ov),q,ov))
    _,q,ov=max(cand); uq.add(q)
    qn=[p.get('net') for p in cm[q]['pins']]
    qsig=[n for n in qn if n and n!='GND' and n not in ov]
    assert len(qsig)==1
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

# 模板位置 (B06-3 after 中 rot=90 的 U)
tpl=[]
for c in t['comps']:
    if c['des'].startswith('U') and abs(float(c['rot'])-90)<0.01:
        tpl.append((float(c['x']),float(c['y'])))
tpl.sort()
# 补充 B06-3 中 rot=0 的 3 个位置(改为可行 y)
for tx,ty in [(1074.0,-2650.0),(1854.0,-2650.0),(2624.0,-2650.0)]:
    tpl.append((tx,ty))
tpl.sort()
print('template positions',len(tpl))

# 已固定焊盘/本体
pp=[]; pb=[]
for c in comps:
    d=c['des']
    if d in lay:
        v=lay[d]; pp+=pads_at(c,v['x'],v['y'],v['rot']); pb.append(body_box(c,v['x'],v['y'],v['rot']))
    elif d.startswith('J'):
        pp+=pads_at(c,float(c['x']),float(c['y']),float(c['rot']))
def conflict(c,x,y,rot,extra_pads,extra_bodies):
    for px,py,r,n,ds,ly in pads_at(c,x,y,rot):
        if px-r<X0+EDGE or px+r>X1-EDGE or py-r<Y0+EDGE or py+r>Y1-EDGE: return True
    nb=body_box(c,x,y,rot)
    for ob in pb+extra_bodies:
        if ob[4]!=nb[4]: continue
        ox=min(ob[2],nb[2])-max(ob[0],nb[0]); oy=min(ob[3],nb[3])-max(ob[1],nb[1])
        if ox>0 and oy>0 and ox*oy>4: return True
    for px,py,r,n,ds,ly in pads_at(c,x,y,rot):
        for qx,qy,r2,n2,ds2,ly2 in pp+extra_pads:
            if ds==ds2: continue
            dist=math.hypot(px-qx,py-qy)
            if ly==ly2:
                if n and n2 and n==n2: continue
                if dist-r-r2<GAP: return True
            elif dist-r-r2<0.5: return True
    return False

# J 连接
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
# 按封装 L 降序分配位置: 大件优先占据 y 余量大的模板位
def slot_cap(tx,ty,c):
    # 以模板位周围最近 U(已定) 的 y 距离衡量容量
    return None
order=sorted(Us,key=lambda c:(-fpL(c['fp']),-ideal(c)[1]))
# 模板位按其"邻居 y 间隔"排序: 间隔大的优先给大件
slot_score=[]
for i,(tx,ty) in enumerate(tpl):
    near=[abs(tpl[j][1]-ty) for j in range(len(tpl)) if j!=i and abs(tpl[j][0]-tx)<400]
    slot_score.append((min(near) if near else 9999,i))
slot_score.sort(reverse=True)
assign={}; used=set(); ep=[]; eb=[]
for c in order:
    found=None
    for cap,i in slot_score:
        if i in used: continue
        tx,ty=tpl[i]
        # 微调 y: 在 ty 附近 ±60 找可行位
        for dy in (0,-20,20,-40,40,-60,60,-80,80):
            if not conflict(c,tx,ty+dy,90,ep,eb):
                found=(i,tx,ty+dy); break
        if found: break
    assert found, f'no slot for {c["des"]}'
    i,x,yy=found; used.add(i)
    assign[c['des']]=(x,yy)
    ep+=pads_at(c,x,yy,90); eb.append(body_box(c,x,yy,90))
for d,(x,yy) in assign.items(): lay[d]={'x':round(x,2),'y':round(yy,2),'rot':90,'layer':1}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('assigned',len(assign))
json.dump({'pairs':pairs,'led_y':led_y,'u':{d:{'x':round(v[0],2),'y':round(v[1],2)} for d,v in assign.items()}},
          open('tools/B08_batch/_work/b084_meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
