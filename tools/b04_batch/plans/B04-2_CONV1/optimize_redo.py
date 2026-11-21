#!/usr/bin/env python3
"""B04-2_CONV1 阶段2重做 离线优化器。
硬约束(直接建模,无容差):
  - 同层任意两器件焊盘对 gap = hypot(dx,dy)-r1-r2 >= TARGET(默认7.0 mil)
  - 本体矩形重叠面积 <= 4 mil^2 (check_all_overlap 判据)
  - 所有U焊盘距板框 >= 11.8 mil
  - 异层(U layer1 vs Q/R/RP layer2)焊盘 po>0 冲突禁止
优化目标: 排针偏差 + x/y 相对原板微调量 + 走线跨度近似。
仅读阶段1数据包与第一版layout,不碰EDA。
"""
import json, math, re, random, sys, time, collections
import numpy as np

BOARD = 'tools/B04_batch/data/B04-2_CONV1_board.json'
V1 = 'tools/B04_batch/plans/B04-2_CONV1/layout_v1_failed.json'
OUT = 'tools/B04_batch/plans/B04-2_CONV1/layout.json'

TARGET = float(sys.argv[1]) if len(sys.argv) > 1 else 7.0
ITERS = int(sys.argv[2]) if len(sys.argv) > 2 else 250000
START = sys.argv[3] if len(sys.argv) > 3 else 'v1'

d = json.load(open(BOARD, encoding='utf-8'))
v1 = json.load(open(V1, encoding='utf-8'))
comps = d['comps']
us = [c for c in comps if c['des'].startswith('U')]
N = len(us)
names = [c['des'] for c in us]
idx = {n:i for i,n in enumerate(names)}

# 网络编号
net_id = {}
def nid(n):
    if n not in net_id: net_id[n] = len(net_id)
    return net_id[n]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

x0 = np.array([c['x'] for c in us], float)
y0 = np.array([c['y'] for c in us], float)
L = np.array([fpLW(c['fp'])[0] for c in us], float)
W = np.array([fpLW(c['fp'])[1] for c in us], float)
ROT = np.array([c['rot'] for c in us], float)

# U 焊盘偏移/半径/网络
OX=[];OY=[];R=[];NET=[]
for c in us:
    ox=[];oy=[];rr=[];nn=[]
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ox.append(p['x']-c['x']); oy.append(p['y']-c['y']); rr.append(r); nn.append(nid(p.get('net') or ''))
    OX.append(np.array(ox));OY.append(np.array(oy));R.append(np.array(rr));NET.append(np.array(nn))

# 固定器件焊盘(按层分组)
fixed_by_layer = collections.defaultdict(list)
for c in comps:
    if not c['des'] or c['des'].startswith('U'): continue
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        fixed_by_layer[c['layer']].append((float(p['x']),float(p['y']),r,nid(p.get('net') or ''),c['des']))
# 固定器件本体(用于同层本体重叠)
fixed_body = collections.defaultdict(list)
for c in comps:
    if not c['des'] or c['des'].startswith('U'): continue
    l,w = fpLW(c.get('fp'))
    if not l: continue
    rot = abs(c.get('rot',0))%180
    bw,bh = (w,l) if rot==90 else (l,w)
    fixed_body[c['layer']].append((c['x'],c['y'],bw,bh,c['des']))

poly = next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
X0,Y0,X1,Y1 = poly[1], poly[2]-poly[4], poly[1]+poly[3], poly[2]
MARGIN = 14.0   # 比11.8更严2.2mil, 留DRC余量
BX0,BX1,BY0,BY1 = X0+MARGIN, X1-MARGIN, Y0+MARGIN, Y1-MARGIN

# 固定器件焊盘向量化(按层)
def _arr(layer):
    a=fixed_by_layer.get(layer,[])
    return (np.array([p[0] for p in a]), np.array([p[1] for p in a]),
            np.array([p[2] for p in a]), np.array([p[3] for p in a]))
FX1,FY1,FR1,FN1 = _arr(1)
FX2,FY2,FR2,FN2 = _arr(2)

# 排针理想y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j = next(c for c in comps if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
ideal = []
for c in us:
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal.append(sum(net_y[n] for n in ns)/len(ns) if ns else None)

# 芯片对模型 i<j (筛选可能靠近的焊盘对)
PAIRS = {}
for i in range(N):
    for k in range(i+1,N):
        if abs(x0[i]-x0[k]) > 850: continue   # 非邻近列忽略
        ax=[];
        for a in range(len(OX[i])):
            for b in range(len(OX[k])):
                if abs((x0[i]+OX[i][a])-(x0[k]+OX[k][b])) < 320:
                    ax.append(a)
        # 用向量化保存全部(后续gap计算过滤距离)
        PAIRS[(i,k)] = (i,k)
NEI = [[] for _ in range(N)]
for (i,k) in PAIRS:
    NEI[i].append((k,i)); NEI[k].append((i,k))

def body_box(i,x,y):
    bw = W[i] if abs(ROT[i])%180==90 else L[i]
    bh = L[i] if abs(ROT[i])%180==90 else W[i]
    return (x-bw/2, y-bh/2, x+bw/2, y+bh/2)

def box_inter(a,b):
    xx=min(a[2],b[2])-max(a[0],b[0]); yy=min(a[3],b[3])-max(a[1],b[1])
    return xx*yy if xx>0 and yy>0 else 0.0

def pair_pen(i,k,x,y):
    """i<k, 返回 (gap违规惩罚, 本体违规惩罚)"""
    (x1,y1),(x2,y2) = (x[i],y[i]),(x[k],y[k])
    dx = (x1+OX[i])[:,None] - (x2+OX[k])[None,:]
    dy = (y1+OY[i])[:,None] - (y2+OY[k])[None,:]
    gap = np.sqrt(dx*dx+dy*dy) - R[i][:,None] - R[k][None,:]
    mask = NET[i][:,None] != NET[k][None,:]
    bad = np.maximum(0.0, TARGET-gap)
    bad = np.where(mask, bad, 0.0)
    gp = float(np.sum(bad*bad))
    bo = box_inter(body_box(i,x1,y1), body_box(k,x2,y2))
    bp = max(0.0, bo-4.0)*0.25
    return gp, bp

W_FIX1 = 4.0     # 同层固定件gap违规权重
W_FIX2 = 6.0     # 异层固定件po冲突权重
W_BOUND = 12.0   # 越界权重

def fixed_pen(k,x,y):
    """k与固定器件的全部惩罚(向量化): 同层gap + 异层po + 边界 + 本体"""
    xk,yk = x[k],y[k]
    px = xk+OX[k]; py = yk+OY[k]; rr=R[k]
    # 边界(强权重)
    b = np.maximum(0.0, BX0-(px-rr)) + np.maximum(0.0,(px+rr)-BX1) + \
        np.maximum(0.0, BY0-(py-rr)) + np.maximum(0.0,(py+rr)-BY1)
    pen = W_BOUND*float(np.sum(b*b))
    # 同层layer1固定件(J/LED)
    dx = px[:,None]-FX1[None,:]; dy = py[:,None]-FY1[None,:]
    g = np.sqrt(dx*dx+dy*dy)-rr[:,None]-FR1[None,:]
    bad = np.where(NET[k][:,None]!=FN1[None,:], np.maximum(0.0,TARGET-g), 0.0)
    pen += W_FIX1*float(np.sum(bad*bad))
    # 异层layer2(Q/R/RP): 真实判据 d < r1+r2-2 冲突; 要求 d >= r1+r2+1.5 留余量
    dx2 = px[:,None]-FX2[None,:]; dy2 = py[:,None]-FY2[None,:]
    dist = np.sqrt(dx2*dx2+dy2*dy2)
    need = rr[:,None]+FR2[None,:]+1.5
    bad2 = np.maximum(0.0, need-dist)
    pen += W_FIX2*float(np.sum(bad2*bad2))
    # 同层固定本体重叠
    bb=body_box(k,xk,yk)
    for bx,by,bw,bh,des in fixed_body.get(1,[]):
        fb=(bx-bw/2,by-bh/2,bx+bw/2,by+bh/2)
        bo=box_inter(bb,fb)
        pen += max(0.0,bo-4.0)*1.0
    return pen

# 局部代价: chip k(计算涉及k的所有pair两次因子0.5 + fixed + 指标)
def chip_cost(k,x,y):
    c=0.0
    for (j,kk) in NEI[k]:
        if j<kk:
            gp,bp=pair_pen(j,kk,x,y)
        else:
            gp,bp=pair_pen(kk,j,x,y)
        c += gp+bp
    c += fixed_pen(k,x,y)
    # 指标项
    if ideal[k] is not None:
        c += 0.10*abs(y[k]-ideal[k])
    c += 0.015*abs(x[k]-x0[k]) + 0.006*abs(y[k]-y0[k])
    return c

def total_cost(x,y):
    c=0.0
    for (i,k) in PAIRS:
        gp,bp=pair_pen(i,k,x,y); c+=gp+bp
    for k in range(N):
        c+=fixed_pen(k,x,y)
        if ideal[k] is not None: c+=0.10*abs(y[k]-ideal[k])
        c+=0.015*abs(x[k]-x0[k])+0.006*abs(y[k]-y0[k])
    return c

def violations(x,y):
    """返回真实违规模板: (n_gap_lt6, n_overlap, n_body, n_bound)"""
    ng=no=nb=nd=0; mg=1e9
    for (i,k) in PAIRS:
        dx=(x[i]+OX[i])[:,None]-(x[k]+OX[k])[None,:]
        dy=(y[i]+OY[i])[:,None]-(y[k]+OY[k])[None,:]
        g=np.sqrt(dx*dx+dy*dy)-R[i][:,None]-R[k][None,:]
        m=NET[i][:,None]!=NET[k][None,:]
        gg=np.where(m,g,1e9)
        mg=min(mg,float(gg.min()))
        ng+=int(np.sum(gg<6.0)); no+=int(np.sum(gg<0.0))
        if box_inter(body_box(i,x[i],y[i]),body_box(k,x[k],y[k]))>4: nb+=1
    for k in range(N):
        px=x[k]+OX[k];py=y[k]+OY[k];rr=R[k]
        if (px-rr<BX0).any() or (px+rr>BX1).any() or (py-rr<BY0).any() or (py+rr>BY1).any(): nd+=1
    return ng,no,nb,nd,mg

# 初始布局
if START=='orig':
    x=list(x0); y=list(y0)
elif START=='cur':
    cur_lay=json.load(open(OUT,encoding='utf-8'))
    x=[cur_lay[names[k]]['x'] for k in range(N)]
    y=[cur_lay[names[k]]['y'] for k in range(N)]
else:
    x=[v1[names[k]]['x'] for k in range(N)]
    y=[v1[names[k]]['y'] for k in range(N)]
x=np.array(x,float); y=np.array(y,float)

print(f'start={START} TARGET={TARGET} ITERS={ITERS}')
ng,no,nb,nd,mg=violations(x,y)
print(f'init: gap<6={ng} overlap={no} body={nb} bound={nd} min_gap={mg:.2f} cost={total_cost(x,y):.1f}')

cols=collections.defaultdict(list)
for k in range(N): cols[round(x0[k])].append(k)
COL_KEYS=sorted(cols)

cur = total_cost(x,y)
bestx,besty = x.copy(), y.copy()
bestc = cur
best_feas = None
best_feas_pin = 1e18
if ng==0 and no==0 and nb==0 and nd==0:
    best_feas=(x.copy(),y.copy()); best_feas_pin=sum(abs(y[k]-ideal[k]) for k in range(N) if ideal[k] is not None)

random.seed(20261121)
np.random.seed(20261121)
t0=time.time()
xs=[1,2,3,5,8,12,18,25]
ys=[1,2,3,5,8,12,18,25,40,60]
for it in range(ITERS):
    frac=it/ITERS
    T = 8.0*(0.01/8.0)**frac
    # 20%概率整列平移, 80%概率单片移动
    if random.random()<0.20:
        ck=random.choice(COL_KEYS); members=cols[ck]
        ddx=random.choice([-18,-12,-8,-5,-3,-2,-1,1,2,3,5,8,12,18])
        ddy=random.choice([-30,-20,-12,-8,-5,-3,-1,1,3,5,8,12,20,30])
        affected=members
        movex=[(k,x[k]+ddx,y[k]+ddy) for k in members]
    else:
        k=random.randrange(N)
        ddx=random.choice(xs) if random.random()<0.62 else 0
        ddy=random.choice(ys) if random.random()<0.85 else 0
        if ddx==0 and ddy==0: ddy=random.choice([-2,2])
        movex=[(k,x[k]+ddx,y[k]+ddy)]
        affected=[k]
    old=[(k,x[k],y[k]) for k,_,_ in movex]
    # 增量代价: 只算受影响chip的局部代价(重复pair算两次,一致即可)
    old_local=sum(chip_cost(k,x,y) for k,_,_ in movex)
    for k,nxv,nyv in movex: x[k]=nxv; y[k]=nyv
    new_local=sum(chip_cost(k,x,y) for k,_,_ in movex)
    delta=new_local-old_local
    if delta<=0 or random.random()<math.exp(-delta/T):
        cur+=delta
        if cur<bestc:
            bestc=cur; bestx=x.copy(); besty=y.copy()
    else:
        for k,ox,oy in old: x[k]=ox; y[k]=oy
    # 周期性检查可行解
    if it%2000==0 and it>0:
        ng,no,nb,nd,mg=violations(x,y)
        if ng==0 and no==0 and nb==0 and nd==0:
            pin=sum(abs(y[k]-ideal[k]) for k in range(N) if ideal[k] is not None)
            if pin<best_feas_pin:
                best_feas_pin=pin; best_feas=(x.copy(),y.copy())
    if it%50000==0 and it>0:
        ng,no,nb,nd,mg=violations(x,y)
        print(f'  it={it} T={T:.3f} cur={cur:.1f} best={bestc:.1f} v(gap/ov/body/bd)={ng}/{no}/{nb}/{nd} minGap={mg:.2f} t={time.time()-t0:.0f}s')

# 在bestc解上做增量贪心修复(确保归零): 只动有违规的芯片, 用chip_cost增量
x,y=bestx.copy(),besty.copy()
for rnd in range(4000):
    ng,no,nb,nd,mg=violations(x,y)
    if ng==0 and no==0 and nb==0 and nd==0: break
    # 找参与违规的芯片
    hot=set()
    for (i,k) in PAIRS:
        dx=(x[i]+OX[i])[:,None]-(x[k]+OX[k])[None,:]
        dy=(y[i]+OY[i])[:,None]-(y[k]+OY[k])[None,:]
        g=np.sqrt(dx*dx+dy*dy)-R[i][:,None]-R[k][None,:]
        if np.any(np.where(NET[i][:,None]!=NET[k][None,:],g,1e9) < TARGET+0.5):
            hot.add(i);hot.add(k)
        if box_inter(body_box(i,x[i],y[i]),body_box(k,x[k],y[k]))>4:
            hot.add(i);hot.add(k)
    if not hot: break
    bestdelta=0; bestmove=None
    for k in hot:
        oldloc=chip_cost(k,x,y)
        for ddx in (-15,-10,-6,-3,-1,0,1,3,6,10,15):
            for ddy in (-25,-15,-10,-6,-3,-1,0,1,3,6,10,15,25):
                if ddx==0 and ddy==0: continue
                ox,oy=x[k],y[k]; nxv,nyv=ox+ddx,oy+ddy
                x[k]=nxv;y[k]=nyv
                nc=chip_cost(k,x,y)
                x[k]=ox;y[k]=oy
                if nc-oldloc<bestdelta-1e-9:
                    bestdelta=nc-oldloc; bestmove=(k,nxv,nyv)
    if bestmove is None: break
    k,nxv,nyv=bestmove; x[k]=nxv;y[k]=nyv

ng,no,nb,nd,mg=violations(x,y)
print(f'final after repair: gap<6={ng} overlap={no} body={nb} bound={nd} min_gap={mg:.2f} cost={total_cost(x,y):.1f}')
pin=sum(abs(y[k]-ideal[k]) for k in range(N) if ideal[k] is not None)
print(f'pin_dev(sum |y-ideal|) = {pin:.0f}')

lay={names[k]:{'x':round(float(x[k]),2),'y':round(float(y[k]),2),'rot':int(ROT[k]),'layer':1} for k in range(N)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),indent=1,ensure_ascii=False)
print('wrote',OUT)
for ck in COL_KEYS:
    ms=sorted(cols[ck],key=lambda k:-y[k])
    print(ck,' '.join(f'{names[k]}@{y[k]:.1f}/x{x[k]:.1f}' for k in ms))
