#!/usr/bin/env python3
"""8 列方案局部搜索: 最小化 strict_check 违规数。"""
import json,re,math,random
from collections import defaultdict
b=json.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
cm={c['des']:c for c in b['comps']}
Y0=-3228.3465; E=11.8
COLS=[375.0,770.0,1184.3,1592.3,1989.3,2400.0,2817.8,3235.7]
CS=[4,4,4,3,4,4,4,4]
def fpL(fp):
 m=re.search(r'L([\d.]+)-W',fp or ''); return float(m.group(1))*1000/25.4
def prad(p):
 pa=p.get('pad') or []; return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
def hy(c): return max(abs(float(p['x'])-float(c['x']))+prad(p) for p in c['pins'])
def hx(c): return max(abs(float(p['y'])-float(c['y']))+prad(p) for p in c['pins'])
def pads(c,x,y):
 out=[]
 for p in c['pins']:
  dx=float(p['x'])-float(c['x']); dy=float(p['y'])-float(c['y'])
  out.append((x-dy,y+dx,prad(p),p.get('net') or '',c['des']))
 return out
def box(c,x,y):
 L=fpL(c['fp']); m=re.search(r'L[\d.]+-W([\d.]+)',c['fp']); W=float(m.group(1))*1000/25.4
 return (x-W/2,y-L/2,x+W/2,y+L/2)
US0=[d for d in cm if d.startswith('U')]; L={d:fpL(cm[d]['fp']) for d in US0}; HY={d:hy(cm[d]) for d in US0}
US=US0
def place(order,g):
 ys=[0]
 for i in range(1,len(order)): ys.append(ys[-1]-(L[order[i-1]]+L[order[i]])/2-g)
 top=-E-HY[order[0]]; bot=Y0+E+HY[order[-1]]
 if top-bot < ys[0]-ys[-1]: return None
 off=(top+bot)/2-(ys[0]+ys[-1])/2
 return [off+v for v in ys]
def eval_assign(a):
 viol=0; coords={}
 for ci,col in enumerate(a):
  o=sorted(col,key=lambda d:-ideal[d])
  ys=place(o,8.0)
  if ys is None:
   # 用最小 gap
   ys=place(o,0.0)
   if ys is None: viol+=50; ys=[-1000]*len(o)
  for d,y in zip(o,ys): coords[d]=(COLS[ci],y)
  # 越界
  for d,y in zip(o,ys):
   for px,py,r,n,ds in pads(cm[d],COLS[ci],y):
    if py-r<Y0+E or py+r>-E: viol+=1
 # 同层 pad gap & 本体
 P=[]
 for d,(x,y) in coords.items(): P+=pads(cm[d],x,y)
 BX={d:box(cm[d],*coords[d]) for d in coords}
 for i in range(len(P)):
  x1,y1,r1,n1,d1=P[i]
  for j in range(i+1,len(P)):
   x2,y2,r2,n2,d2=P[j]
   if d1==d2: continue
   if n1 and n2 and n1==n2: continue
   if math.hypot(x1-x2,y1-y2)-r1-r2<6.0: viol+=1
 ds=list(BX)
 for i in range(len(ds)):
  for j in range(i+1,len(ds)):
   bb1=BX[ds[i]]; bb2=BX[ds[j]]
   ox=min(bb1[2],bb2[2])-max(bb1[0],bb2[0]); oy=min(bb1[3],bb2[3])-max(bb1[1],bb2[1])
   if ox>0 and oy>0 and ox*oy>4: viol+=5
 return viol,coords

J=[c for c in b['comps'] if c['des'].startswith('J')][0]
jn=defaultdict(list)
for p in J['pins']:
 if p.get('net'): jn[p['net']].append(float(p['y']))
jy={n:sum(v)/len(v) for n,v in jn.items()}
ideal={}
for d in US:
 ns=set(p.get('net') for p in cm[d]['pins'] if p.get('net'))
 h=[jy[n] for n in ns if n in jy]
 ideal[d]=sum(h)/len(h) if h else -2000

# 初始
a=[[] for _ in range(8)]
big=sorted([d for d in US if L[d]>900],key=lambda d:-L[d])
sm=sorted([d for d in US if L[d]<=900],key=lambda d:-len(set(p.get('net') for p in cm[d]['pins'])))
a[3]=big[:3]; rest=big[3:]+sm
ci=0
for d in rest:
 while ci<8 and len(a[ci])>=CS[ci]: ci+=1
 a[ci].append(d)
bestv,_=eval_assign(a); best=[list(c) for c in a]
print('init viol',bestv)
random.seed(7)
for it in range(30000):
 na=[list(c) for c in best]
 i=random.randrange(8); j=random.randrange(8)
 if not na[i] or len(na[j])>=CS[j]: continue
 x=na[i].pop(random.randrange(len(na[i]))); na[j].append(x)
 v,_=eval_assign(na)
 if v<=bestv:
  if v<bestv: bestv=v; print('it',it,'viol',v)
  best=na
  if v==0: break
print('best viol',bestv)
for ci,c in enumerate(best): print(COLS[ci],sorted(c,key=lambda d:-ideal[d]))
json.dump({'cols':[{'x':COLS[i],'order':sorted(c,key=lambda d:-ideal[d])} for i,c in enumerate(best)],'viol':bestv},
          open('tools/B08_batch/_work/best8.json','w'),indent=1)
