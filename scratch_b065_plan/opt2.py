#!/usr/bin/env python3
"""B06-5_CONV2 离线布局优化 v2（纯本地）
保持原 7 竖列的成员数量/x中心不变；U8031(x770)与 6 片水平芯片固定不动。
- 列内按排针理想 y(含强连接伪理想)排序，顶片贴板顶，片间间隙 GAP=11mil
- SA: 列间等值交换 + 每列纵向偏移(0~32mil)
- 硬约束: 板框内 / 逐焊盘与固定器件(U8031+水平)间隙>=8mil / 列内本体间隙>=8mil
- 目标: 排针偏差(1.0)+靠左偏好(jc*idx*80)+强连接(0.06)+偏移惩罚
"""
import json,re,collections,math,random,copy,sys

BOARD='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
OUT='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/layout.json'
b=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'],p['x']+r-c['x']]
    return max(max(xs),-min(xs))
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys += [p['y']-r-c['y'],p['y']+r-c['y']]
    return max(max(ys),-min(ys))

Us=[c for c in b['comps'] if c['des'].startswith('U')]
Udes=[c['des'] for c in Us]
L={d:fpLW(comps[d]['fp'])[0] for d in Udes}
HW={d:pad_hw(comps[d]) for d in Udes}
VH={d:pad_vh(comps[d]) for d in Udes}
ROT={d:comps[d]['rot'] for d in Udes}
LAY={d:comps[d]['layer'] for d in Udes}
X={d:comps[d]['x'] for d in Udes}
HORIZ={d for d in Udes if abs(comps[d]['rot'])%180==0}
FIXED_U={'U8031'}   # 独立列 x=770，固定

# 排针理想 y
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};jc={}
for d in Udes:
    jn=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    jc[d]=len(jn)
    ideal[d]=sum(net_y[n] for n in jn)/len(jn) if jn else None

uw=collections.Counter();net2u=collections.defaultdict(set)
for d in Udes:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):uw[(us[i],us[k])]+=1

neighbors=collections.defaultdict(list)
for (x,y),n in uw.items():
    if n>=4:
        neighbors[x].append((y,n));neighbors[y].append((x,n))
pseudo={}
for d in Udes:
    if ideal[d] is not None:pseudo[d]=ideal[d];continue
    vals=[(ideal[nb]*w,w) for nb,w in neighbors[d] if ideal[nb] is not None]
    pseudo[d]=sum(v*w for v,w in vals)/sum(w for v,w in vals) if vals else -1600.0

# 列: 用当前 x 分组(容差 80), 排除 U8031 与水平
COLX=[400.0,848.0,1306.0,1750.0,2194.0,2638.0,3098.0]
INIT=[[] for _ in COLX]
for d in Udes:
    if d in HORIZ or d in FIXED_U:continue
    ci=min(range(7),key=lambda k:abs(COLX[k]-comps[d]['x']))
    INIT[ci].append(d)
for col in INIT: col.sort(key=lambda d:-comps[d]['y'])
CAP=[len(c) for c in INIT]
print('CAP',CAP,'sum',sum(CAP))

# 固定器件的逐 pin 偏移/半径（用于 pad clearance）
def pinlist(c):
    out=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        out.append((p['x']-c['x'],p['y']-c['y'],r))
    return out
PIN={d:pinlist(comps[d]) for d in Udes}
FIXED=[d for d in HORIZ]+list(FIXED_U)
FIXPOS={d:(comps[d]['x'],comps[d]['y']) for d in FIXED}

GAP=11.0
DEBUG=False

def min_pad_gap(d1,x1,y1,d2,x2,y2):
    best=1e9
    for dx1,dy1,r1 in PIN[d1]:
        for dx2,dy2,r2 in PIN[d2]:
            dd=math.hypot((x1+dx1)-(x2+dx2),(y1+dy1)-(y2+dy2))-r1-r2
            if dd<best:best=dd
    return best

def place(assign,offs):
    ys={}
    for ci,col in enumerate(assign):
        y1=-13.0-VH[col[0]]-offs[ci]
        ys[col[0]]=y1
        for i in range(1,len(col)):
            y1-=(L[col[i-1]]+L[col[i]])/2+GAP
            ys[col[i]]=y1
        bot=min(ys[d]-VH[d] for d in col)
        if bot < -3216.0:
            if DEBUG:print('FAIL bottom',ci,col,round(bot,1))
            return None
        # 逐焊盘校验与固定器件间隙
        for d in col:
            for fd in FIXED:
                fx,fy=FIXPOS[fd]
                g=min_pad_gap(d,X[d],ys[d],fd,fx,fy)
                if g<8:
                    if DEBUG:print('FAIL fixed',ci,d,fd,round(g,1))
                    return None
    # 列间逐焊盘校验
    for ci in range(7):
        for cj in range(ci+1,7):
            if not assign[ci] or not assign[cj]:continue
            # 逐对检查(不再用列中心简化)
            if False:continue
            for d in assign[ci]:
                for e in assign[cj]:
                    g=min_pad_gap(d,X[d],ys[d],e,X[e],ys[e])
                    if g<8:
                        if DEBUG:print('FAIL col-col',ci,cj,d,e,round(g,1))
                        return None
    return ys

def cost(assign,offs,ys):
    xof=dict(X)
    xof.update({d:FIXPOS[d][0] for d in FIXED})
    yof=dict(ys);yof.update({d:FIXPOS[d][1] for d in FIXED})
    c=0.0
    for d in Udes:
        if ideal[d] is not None and d in yof:
            c+=abs(yof[d]-ideal[d])
    for ci,col in enumerate(assign):
        for d in col:c+=jc[d]*ci*80.0
    for (x,y),n in uw.items():
        if n>=4:
            dist=abs(xof[x]-xof[y])+abs(yof[x]-yof[y])
            c+=dist*n*0.06
    c+=sum(o*3 for o in offs)
    # 列内理想y逆序惩罚(软): 上方的芯片理想y应>=下方
    for col in assign:
        for i in range(len(col)):
            for k in range(i+1,len(col)):
                if pseudo[col[i]] < pseudo[col[k]]-1:
                    c+=250
    return c

def tc(assign,offs):
    ys=place(assign,offs)
    if ys is None:return None,None
    return cost(assign,offs,ys),ys

DEBUG=True
cur=copy.deepcopy(INIT);coff=[0.0]*7
cc,cys=tc(cur,coff)
if cc is None:print('INIT invalid');sys.exit(1)
bestc=cc;best=copy.deepcopy(cur);bestoff=list(coff);bestys=cys
DEBUG=False
random.seed(20261121)
ITERS=250000
for it in range(ITERS):
    T=6000.0*(2.0/6000.0)**(it/ITERS)
    new=copy.deepcopy(cur);noff=list(coff)
    r=random.random()
    if r<0.60:
        ci,cj=random.sample(range(7),2)
        if new[ci] and new[cj]:
            a=random.randrange(len(new[ci]));bb=random.randrange(len(new[cj]))
            new[ci][a],new[cj][bb]=new[cj][bb],new[ci][a]
    elif r<0.85:
        ci=random.randrange(7)
        if len(new[ci])>=2:
            a,bb=random.sample(range(len(new[ci])),2)
            new[ci][a],new[ci][bb]=new[ci][bb],new[ci][a]
    else:
        ci=random.randrange(7);noff[ci]=random.uniform(0,32)
    nc,nys=tc(new,noff)
    if nc is None:continue
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc,coff,cys=new,nc,noff,nys
        if nc<bestc:bestc=nc;best=copy.deepcopy(new);bestoff=list(noff);bestys=nys

print('\nBEST cost=%.0f init=%.0f'%(bestc,cc))
for ci,col in enumerate(best):
    print('  x=%.0f off=%.1f:'%(COLX[ci],bestoff[ci])+' '.join('%s@%.0f'%(d,bestys[d]) for d in col))
out={}
for ci,col in enumerate(best):
    for d in col:out[d]={'x':X[d],'y':round(bestys[d],1),'rot':ROT[d],'layer':LAY[d]}
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,'entries',len(out))
