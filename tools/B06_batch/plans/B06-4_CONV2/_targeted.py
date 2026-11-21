#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""针对性方案: 保持原8列/原rot; U8148旋转rot=0并强制放x2513列底部; 列内按ideal排序间隙8; 列偏移搜索。"""
import json,re,math,collections,random,sys
import numpy as np

ROOT=r'D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in board['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
BY0,BY1=-3228.3465,0.0;EDGE=11.8;GAP=8.0

def fpLW(fp):
 m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
 return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)

def mkpo(c,rot):
 po=[(p['x']-c['x'],p['y']-c['y'],max(p['pad'][1],p['pad'][2])/2,p['net'] or '') for p in c['pins']]
 if rot==0:po=[(-b,a,r,n) for a,b,r,n in po]
 return po

info={}
for d,c in comps.items():
 if not d.startswith('U'):continue
 L,W=fpLW(c['fp']);rot=int(c.get('rot',0))%180
 if d=='U8148':rot=0
 po=mkpo(c,rot)
 hy=L/2 if rot==90 else W/2;hx=W/2 if rot==90 else L/2
 hw=max(abs(a)+r for a,b,r,n in po);vh=max(abs(b)+r for a,b,r,n in po)
 po_num=np.array([[a,b,r] for a,b,r,n in po])
 info[d]=dict(x=float(c['x']),y=float(c['y']),rot=rot,layer=c.get('layer',1),
   hy=hy,hx=hx,hw=hw,vh=vh,po=po_num,
   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP))
chips=list(info);N=len(chips)
j=next(c for c in board['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
 if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
 ns=info[d]['nets']&set(net_y)
 info[d]['ideal']=sum(net_y[n] for n in ns)/len(ns) if ns else info[d]['y']
 info[d]['npin']=len(ns)

COLS=[450,865,1265,1668,1900,2085,2513,3078]
assign={x:[d for d in chips if round(info[d]['x'])==x] for x in COLS}
# U8148 强制放 x2513 列底部: 排序时排最后
for x in COLS:
 assign[x].sort(key=lambda d:(1 if d=='U8148' else 0, -info[d]['ideal']))

rel={};meta={}
for x in COLS:
 col=assign[x]
 if not col:continue
 y={};v=0.0
 for i,d in enumerate(col):
  if i>0:v-=info[col[i-1]]['hy']+info[d]['hy']+GAP
  y[d]=v
 top,bot=col[0],col[-1]
 rel[x]=y
 lo=BY0+EDGE-(y[bot]-info[bot]['vh']);hi=BY1-EDGE-(y[top]+info[top]['vh'])
 meta[x]=(lo,hi)
 print(f'x={x} n={len(col)} off∈[{lo:.0f},{hi:.0f}] '+' '.join(col))

def build(off):
 P={}
 for x in COLS:
  if x not in rel:continue
  for d,y in rel[x].items():P[d]=(float(x),y+off[x])
 return P

def violations(P,det=False):
 v=0;D=[]
 for d in chips:
  xx,yy=P[d]
  if xx-info[d]['hw']<EDGE-.01 or xx+info[d]['hw']>3937-EDGE+.01 or yy-info[d]['vh']<BY0+EDGE-.01 or yy+info[d]['vh']>BY1-EDGE+.01:
   v+=1;D.append((d,'edge'))
 for i in range(N):
  a=chips[i];ax,ay=P[a];pa=info[a]['po'];na=info[a]['nets']
  for k in range(i+1,N):
   b=chips[k];bx,by=P[b];dx=abs(bx-ax);dy=abs(by-ay)
   ox=info[a]['hx']+info[b]['hx']-dx;oy=info[a]['hy']+info[b]['hy']-dy
   if ox>0 and oy>0 and ox*oy>4:v+=1;D.append((a,b,'body',round(ox*oy)));continue
   if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6:continue
   if na&info[b]['nets']:continue
   pb=info[b]['po']
   ddx=(ax+pa[:,0][:,None])-(bx+pb[:,0][None,:]);ddy=(ay+pa[:,1][:,None])-(by+pb[:,1][None,:])
   if np.any(ddx*ddx+ddy*ddy<(pa[:,2][:,None]+pb[:,2][None,:]+6)**2):v+=1;D.append((a,b,'pad'))
 return (v,D) if det else v

def col_viol(P,x):
 v=0
 for d in chips:
  if P[d][0]!=x:continue
  xx,yy=P[d]
  if xx-info[d]['hw']<EDGE-.01 or xx+info[d]['hw']>3937-EDGE+.01 or yy-info[d]['vh']<BY0+EDGE-.01 or yy+info[d]['vh']>BY1-EDGE+.01:v+=1
 for i in range(N):
  a=chips[i]
  for k in range(i+1,N):
   b=chips[k]
   if P[a][0]!=x and P[b][0]!=x:continue
   ax,ay=P[a];bx,by=P[b];dx=abs(bx-ax);dy=abs(by-ay)
   ox=info[a]['hx']+info[b]['hx']-dx;oy=info[a]['hy']+info[b]['hy']-dy
   if ox>0 and oy>0 and ox*oy>4:v+=1;continue
   if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6:continue
   if info[a]['nets']&info[b]['nets']:continue
   pa=info[a]['po'];pb=info[b]['po']
   ddx=(ax+pa[:,0][:,None])-(bx+pb[:,0][None,:]);ddy=(ay+pa[:,1][:,None])-(by+pb[:,1][None,:])
   if np.any(ddx*ddx+ddy*ddy<(pa[:,2][:,None]+pb[:,2][None,:]+6)**2):v+=1
 return v

off={}
for x in COLS:
 if x not in rel:continue
 top=assign[x][0];anchor=info[top]['y']-rel[x][top]
 lo,hi=meta[x];off[x]=min(hi,max(lo,anchor))
P=build(off)
print('\n初始违规=',violations(P))
for dd in violations(P,True)[1][:20]:print('  ',dd)
bestP=P;bestv=violations(P)
random.seed(20260821)
for rnd in range(100):
 for x in COLS:
  if x not in rel:continue
  lo,hi=meta[x];cur=off[x]
  cands=[cur,lo,hi,(lo+hi)/2]+[cur+d for d in range(-400,401,10)]
  cands=[c for c in cands if lo-1e-6<=c<=hi+1e-6]
  bc=cur;bcv=col_viol(build({**off,x:cur}),x)
  for c in cands:
   off[x]=c;cv=col_viol(build(off),x)
   if cv<bcv:bcv=cv;bc=c
  off[x]=bc
 P=build(off);v=violations(P)
 if v<bestv:bestv=v;bestP=P;print(f'轮{rnd}: 违规={v}')
 if v==0:break
print('\n最终违规=',bestv)
if bestv:
 for dd in violations(bestP,True)[1][:30]:print('  REMAIN',dd)
out={}
for d in chips:
 x,y=bestP[d];out[d]=dict(x=round(x,1),y=round(y,1),rot=info[d]['rot'],layer=info[d]['layer'])
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
print('=== 每列相邻本体间隙 ===')
for x in COLS:
 col=sorted(assign[x],key=lambda d:-bestP[d][1]);seg=[]
 for a,b in zip(col,col[1:]):
  g=abs(bestP[b][1]-bestP[a][1])-(info[a]['hy']+info[b]['hy']);seg.append(f'{a}/{b}={g:.1f}')
 print(f' x={x}: '+' '.join(seg))
