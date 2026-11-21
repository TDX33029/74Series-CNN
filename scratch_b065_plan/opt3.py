#!/usr/bin/env python3
"""B06-5_CONV2 离线布局优化 v3（纯本地，确定性逐列枚举）
- 所有 U 保留原始 x/rot/layer，只改 y
- 7 竖列成员固定(U8031 与 6 水平芯片不动)
- 每列枚举 {芯片排列 × 纵向偏移} 求最小代价，硬约束:
    板框内 / 逐焊盘与固定器件(U8031+水平)间隙>=8 / 与相邻列原芯片间隙>=8
- 代价: 排针偏差(1.0)+理想y逆序惩罚(250/对)+强连接(0.06)+偏移惩罚(3/mil)
- 列内本体间隙固定 GAP=11mil (目标 8~12)
"""
import json,re,collections,math,itertools

BOARD='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
OUT='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/layout.json'
b=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800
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
L={d:fpL(comps[d]['fp']) for d in Udes}
HW={d:pad_hw(comps[d]) for d in Udes}
VH={d:pad_vh(comps[d]) for d in Udes}
X={d:comps[d]['x'] for d in Udes}
ROT={d:comps[d]['rot'] for d in Udes}
LAY={d:comps[d]['layer'] for d in Udes}
HORIZ={d for d in Udes if abs(comps[d]['rot'])%180==0}
FIXED_U={'U8031'}
FIXED=[d for d in HORIZ]+list(FIXED_U)
FIXPOS={d:(comps[d]['x'],comps[d]['y']) for d in FIXED}

j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};jc={}
for d in Udes:
    jn=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    jc[d]=len(jn);ideal[d]=sum(net_y[n] for n in jn)/len(jn) if jn else None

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
    if n>=4:neighbors[x].append((y,n));neighbors[y].append((x,n))
pseudo={}
for d in Udes:
    if ideal[d] is not None:pseudo[d]=ideal[d];continue
    vals=[(ideal[nb]*w,w) for nb,w in neighbors[d] if ideal[nb] is not None]
    pseudo[d]=sum(v*w for v,w in vals)/sum(w for v,w in vals) if vals else -1600.0

def pinlist(c):
    return [(p['x']-c['x'],p['y']-c['y'],max((p.get('pad') or [0,63,63])[1:3])/2 if len(p.get('pad') or [])>=3 else 31.5) for p in c['pins']]
PIN={d:pinlist(comps[d]) for d in Udes}
GAP=11.0
COLGAP=[16.0,12.0,11.0,11.0,11.0,11.0,11.0]

def min_pad_gap(d1,x1,y1,d2,x2,y2):
    # bbox 剪枝
    if abs(x1-x2)>HW[d1]+HW[d2]+8 or abs(y1-y2)>VH[d1]+VH[d2]+8:return 1e9
    best=1e9
    for dx1,dy1,r1 in PIN[d1]:
        ax,ay=x1+dx1,y1+dy1
        for dx2,dy2,r2 in PIN[d2]:
            dd=math.hypot(ax-(x2+dx2),ay-(y2+dy2))-r1-r2
            if dd<best:best=dd
    return best

COLS=[[d for d in Udes if d not in HORIZ and d not in FIXED_U and min(range(7),key=lambda k:abs([400,848,1306,1750,2194,2638,3098][k]-comps[d]['x']))==ci] for ci in range(7)]

# 相邻列原始位置(用于交叉检查, 迭代更新)
cur_y={d:comps[d]['y'] for d in Udes}

def place(order,off,ci):
    ys={}
    y1=-13.0-VH[order[0]]-off
    ys[order[0]]=y1
    for i in range(1,len(order)):
        y1-=(L[order[i-1]]+L[order[i]])/2+COLGAP[ci]
        ys[order[i]]=y1
    return ys

def valid_col(ys,ci):
    bot=min(ys[d]-VH[d] for d in ys)
    if bot<-3216.0:return False
    for i,dd in enumerate(ys):
        for ee in list(ys)[i+1:]:
            if min_pad_gap(dd,X[dd],ys[dd],ee,X[ee],ys[ee])<7:return False
    for d in ys:
        for fd in FIXED:
            fx,fy=FIXPOS[fd]
            if min_pad_gap(d,X[d],ys[d],fd,fx,fy)<8:return False
    # 与所有其他列已放置芯片(用 cur_y 中非本列的)
    for d in ys:
        for e in cur_y:
            if e in ys or e in FIXED:continue
            if min_pad_gap(d,X[d],ys[d],e,X[e],cur_y[e])<8:return False
    return True

def cost(ys,ci):
    c=0.0
    for d in ys:
        if ideal[d] is not None:c+=abs(ys[d]-ideal[d])
    order=list(ys)
    for i in range(len(order)):
        for k in range(i+1,len(order)):
            if pseudo[order[i]]<pseudo[order[k]]-1:c+=250
    # 强连接(与所有已放置芯片)
    for (x,y),n in uw.items():
        if n<4:continue
        if x in ys:
            c+=(abs(X[x]-X[y])+abs(ys[x]-cur_y.get(y,FIXPOS.get(y,(0,0))[1])))*n*0.06
        if y in ys:
            c+=(abs(X[y]-X[x])+abs(ys[y]-cur_y.get(x,FIXPOS.get(x,(0,0))[1])))*n*0.06
    return c

# 迭代: 每列枚举排列×偏移, 更新 cur_y
for rnd in range(3):
    for ci,col in enumerate(COLS):
        best=None
        for perm in itertools.permutations(col):
            for off in (0,8,16,24,32):
                ys=place(list(perm),off,ci)
                if not valid_col(ys,ci):continue
                cc=cost(ys,ci)+off*3
                if best is None or cc<best[0]:best=(cc,ys,off)
        if best is None:
            print('NO VALID for col',ci,col);raise SystemExit(1)
        for d,y in best[1].items():cur_y[d]=y
        print('col%d off=%.0f:'%(ci,best[2])+' '.join('%s@%.0f'%(d,best[1][d]) for d in best[1]))

out={}
for d in Udes:
    if d in FIXED:continue
    out[d]={'x':X[d],'y':round(cur_y[d],1),'rot':ROT[d],'layer':LAY[d]}
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,'entries',len(out))
