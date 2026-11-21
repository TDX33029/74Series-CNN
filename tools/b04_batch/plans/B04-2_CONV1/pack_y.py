#!/usr/bin/env python3
"""逐列构造式放置：x 固定，按列搜索可行的 y（列内间距 + 跨列禁止区间）。
DFS + 回溯，y 网格 2mil。
"""
import json, math, sys, re, collections, bisect

BOARD='tools/B04_batch/data/B04-2_CONV1_board.json'
OUT='tools/B04_batch/plans/B04-2_CONV1/layout.json'
d=json.load(open(BOARD,encoding='utf-8'))
chips=[c for c in d['comps'] if c['des'].startswith('U')]
N=len(chips); des=[c['des'] for c in chips]; x=[c['x'] for c in chips]
y0=[c['y'] for c in chips]; rot=[c['rot'] for c in chips]; layer=[c['layer'] for c in chips]

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4
L=[];W=[];PADS=[];PH=[]
for c in chips:
    l,w=fpLW(c['fp']);L.append(l);W.append(w)
    pads=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((p['x']-c['x'],p['y']-c['y'],r));ys+=[p['y']-c['y']-r,p['y']-c['y']+r]
    PADS.append(pads);PH.append((max(ys)-min(ys))/2 if ys else 0)
poly=next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
YMIN=poly[2]-poly[4]+11.8;YMAX=poly[2]-11.8
LO=[YMIN+PH[i]+1.0 for i in range(N)];HI=[YMAX-PH[i]-1.0 for i in range(N)]

def merge(iv):
    iv=sorted(iv);out=[]
    for a,b in iv:
        if b<=a:continue
        if out and a<=out[-1][1]+1e-9:out[-1]=(out[-1][0],max(out[-1][1],b))
        else:out.append((a,b))
    return (out,[a for a,b in out])
def in_iv(v,iv):
    ivs,los=iv;k=bisect.bisect_right(los,v)-1
    return k>=0 and ivs[k][1]>v

MARGIN=0.6
PAIR={}
for i in range(N):
    for j in range(i+1,N):
        dx=abs(x[i]-x[j]);iv=[]
        bx=(W[i]+W[j])/2-dx
        if bx>0:
            by=(L[i]+L[j])/2
            if by*bx>4:iv.append((-(by-4.0/bx+MARGIN),by-4.0/bx+MARGIN))
        for ax,ay,ar in PADS[i]:
            for bxx,byy,br in PADS[j]:
                dd=(x[i]+ax)-(x[j]+bxx);T=ar+br-2.0+MARGIN
                if T>abs(dd):
                    s=math.sqrt(T*T-dd*dd);off=ay-byy
                    iv.append((-off-s,-off+s))
        PAIR[(i,j)]=merge(iv)
FIXIV=[[] for _ in range(N)]
fixed=[c for c in d['comps'] if not c['des'].startswith('U') and c['des']]
for c in fixed:
    fl=c.get('layer');fps=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        fps.append((p['x'],p['y'],r))
    for i in range(N):
        cross=fl!=layer[i];iv=[]
        for ax,ay,ar in PADS[i]:
            for bx,by,br in fps:
                dd=(x[i]+ax)-bx;T=ar+br-2.0+MARGIN
                if cross:T=min(T,88.0-MARGIN)
                if T>abs(dd):
                    s=math.sqrt(T*T-dd*dd);off=ay-by;iv.append((-off-s,-off+s))
        FIXIV[i].extend(iv)
FIXIV=[merge(iv) for iv in FIXIV]

columns=collections.defaultdict(list)
for i in range(N):columns[round(x[i])].append(i)
cols=sorted(columns)
# 排针理想 y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal=[]
for c in chips:
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal.append(sum(net_y[n] for n in ns)/len(ns) if ns else None)

# 每列排序：优先按排针理想 y 降序（理想 y 越接近 0 越靠上）
ORDER=sys.argv[1] if len(sys.argv)>1 else 'ideal'
def sortkey(k):
    if ORDER=='ideal':
        return -(ideal[k] if ideal[k] is not None else -1e6)
    if ORDER=='ideal_asc':
        return (ideal[k] if ideal[k] is not None else 1e6)
    return -y0[k]
col_chips={cx:sorted(columns[cx],key=sortkey) for cx in cols}

def conflict_pair(i,j,yi,yj):
    if i<j:iv=PAIR[(i,j)];v=yi-yj
    else:iv=PAIR[(j,i)];v=yj-yi
    return in_iv(v,iv)

def solve(order):
    placed={}
    def dfs(ci):
        if ci==len(order):return dict(placed)
        cx=order[ci];idxs=col_chips[cx];n=len(idxs)
        req=[]
        for a,b in zip(idxs,idxs[1:]):
            need=(L[a]+L[b])/2+MARGIN+0.4
            req.append(need)
        minspan=sum(req)
        # 候选：顶部 y 与额外间隙
        for extra in (0,2,4,6,8,10,12,15,20,25,30):
            span=minspan+extra*(n-1)
            if span>(min(HI[k] for k in idxs)-max(LO[k] for k in idxs)):continue
            topmax=min(HI[k] for k in idxs)
            topmin=max(LO[k] for k in idxs)+span
            if topmin>topmax:continue
            t=topmax
            while t>=topmin-1e-9:
                ys={};ok=True
                cy=t
                ys[idxs[0]]=cy
                for q in range(n-1):
                    cy-=req[q]+extra
                    ys[idxs[q+1]]=cy
                for k in idxs:
                    if not (LO[k]<=ys[k]<=HI[k]):ok=False;break
                    if in_iv(ys[k],FIXIV[k]):ok=False;break
                if ok:
                    for a in range(n):
                        for b in range(a+1,n):
                            if conflict_pair(idxs[a],idxs[b],ys[idxs[a]],ys[idxs[b]]):ok=False;break
                        if not ok:break
                if ok:
                    for k in idxs:
                        for p,v in placed.items():
                            if conflict_pair(k,p,ys[k],v):ok=False;break
                        if not ok:break
                if ok:
                    for k in idxs:placed[k]=ys[k]
                    r=dfs(ci+1)
                    if r is not None:return r
                    for k in idxs:placed.pop(k,None)
                t-=2
        return None
    return dfs(0)

# 尝试多种列顺序（保持左右物理顺序，但可微调搜索顺序）
orders=[cols]
sol=None
for o in orders:
    sol=solve(o)
    if sol:break
if not sol:
    print('NO SOLUTION with x fixed');sys.exit(1)
print('SOLUTION found')
json.dump({des[i]:{'x':x[i],'y':round(sol[i],2),'rot':rot[i],'layer':layer[i]} for i in range(N)},
          open(OUT,'w',encoding='utf-8'),indent=1)
for cx in cols:
    print(cx,' '.join(f'{des[k]}@{sol[k]:.0f}' for k in col_chips[cx]))
print('wrote',OUT)
