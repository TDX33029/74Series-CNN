#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""高效布局求解: 列内重排起点 + numpy向量化冲突检测 + 退火微调。
硬约束: 本体x重叠时y间隙>=8; 焊盘不同网络间隙>=6; 焊盘在板内。
"""
import json, re, math, collections, random, sys
import numpy as np

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
BX0, BX1 = 0.0, 3937.0079
BY0, BY1 = -3228.3465, 0.0
EDGE = 11.8
CLEAR = 6.0
BODY_GAP = 8.0

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800,254)

info = {}
for d, c in comps.items():
    if not d.startswith('U'): continue
    L, W = fpLW(c['fp']); rot = int(c.get('rot',0))%180
    hy = L/2 if rot==90 else W/2
    hx = W/2 if rot==90 else L/2
    po = np.array([(p['x']-c['x'], p['y']-c['y'],
                    max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5,
                    p['net'] or '') for p in c['pins']], dtype=object)
    hw = max(abs(float(a))+float(r) for a,b,r,n in po)
    vh = max(abs(float(b))+float(r) for a,b,r,n in po)
    info[d] = dict(x=float(c['x']), y=float(c['y']), rot=int(c.get('rot',0)), layer=c.get('layer',1),
                   L=L, W=W, hy=hy, hx=hx, hw=hw, vh=vh,
                   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP),
                   po=po)
chips = sorted(info)
N = len(chips)
idx = {d:i for i,d in enumerate(chips)}

# 排针理想y / 连接权重(仅软目标)
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
    ns = info[d]['nets'] & set(net_y)
    info[d]['npin'] = len(ns)
    info[d]['ideal'] = (sum(net_y[n] for n in ns)/len(ns)) if ns else info[d]['y']
uw = collections.Counter(); net2u = collections.defaultdict(set)
for d in chips:
    for n in info[d]['nets']: net2u[n].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)): uw[(us[i],us[k])]+=1

HX = np.array([info[d]['hx'] for d in chips])
HY = np.array([info[d]['hy'] for d in chips])
HW = np.array([info[d]['hw'] for d in chips])
VH = np.array([info[d]['vh'] for d in chips])
# pad 数值数组(n_i,3): dx,dy,r ; net列表
PAD = [np.array([(float(a),float(b),float(r)) for a,b,r,n in info[d]['po']]) for d in chips]
NET = [[str(n) for a,b,r,n in info[d]['po']] for d in chips]

def count_viol(P, detail=False):
    """P: (N,2) 芯片中心. 返回违规数(本体间隙不足/焊盘<6/越界)."""
    xy = P
    v = 0; det = []
    # 越界
    for i in range(N):
        x,y = xy[i]
        if x-HW[i] < BX0+EDGE-0.01 or x+HW[i] > BX1-EDGE+0.01 or \
           y-VH[i] < BY0+EDGE-0.01 or y+VH[i] > BY1-EDGE+0.01:
            v += 1
            if detail: det.append((chips[i],'edge'))
    # 两两
    for i in range(N):
        xi,yi = xy[i]
        for k in range(i+1,N):
            xj,yj = xy[k]
            dx = abs(xj-xi); dy = abs(yj-yi)
            # 本体间隙(若本体x重叠则y需>=hy和+BODY_GAP)
            if dx < HX[i]+HX[k] and dy < HY[i]+HY[k]+BODY_GAP:
                v += 1
                if detail: det.append((chips[i],chips[k],'body',round(HY[i]+HY[k]+BODY_GAP-dy)))
                continue
            # 焊盘间隙(仅当焊盘包围盒可能接近)
            if dx > HW[i]+HW[k]+CLEAR or dy > VH[i]+VH[k]+CLEAR: continue
            if info[chips[i]]['nets'] & info[chips[k]]['nets']: continue
            pi, pj = PAD[i], PAD[k]
            dxy = np.hypot((xi+pi[:,0])[:,None]-(xj+pj[:,0])[None,:],
                           (yi+pi[:,1])[:,None]-(yj+pj[:,1])[None,:])
            lim = pi[:,2][:,None]+pj[:,2][None,:]+CLEAR
            if np.any(dxy < lim):
                v += 1
                if detail: det.append((chips[i],chips[k],'pad'))
    return (v, det) if detail else v

def soft(P):
    c = 0.0
    for i,d in enumerate(chips):
        x,y = P[i]
        c += abs(y-info[d]['ideal'])*info[d]['npin']*0.5
        c += info[d]['npin']*x*0.02
    for (a,b),n in uw.items():
        if n>=5:
            ia,ib = idx[a],idx[b]
            c += (abs(P[ia,0]-P[ib,0])+abs(P[ia,1]-P[ib,1]))*n*0.3
    return c

# 起点: 列内重排(原y顺序, 间隙8), 保持列中心; U8148 rot改0
import copy
orig = {d: dict(info[d]) for d in chips}
info['U8148']['rot']=0
info['U8148']['hy']=info['U8148']['W']/2
info['U8148']['hx']=info['U8148']['L']/2
info['U8148']['po']=np.array([(-float(b),float(a),float(r),n) for a,b,r,n in orig['U8148']['po']],dtype=object)
info['U8148']['hw']=max(abs(float(a))+float(r) for a,b,r,nt in info['U8148']['po'])
info['U8148']['vh']=max(abs(float(b))+float(r) for a,b,r,nt in info['U8148']['po'])
HY[idx['U8148']]=info['U8148']['hy']; HX[idx['U8148']]=info['U8148']['hx']
HW[idx['U8148']]=info['U8148']['hw']; VH[idx['U8148']]=info['U8148']['vh']
PAD[idx['U8148']]=np.array([(float(a),float(b),float(r)) for a,b,r,n in info['U8148']['po']])
NET[idx['U8148']]=[str(n) for a,b,r,n in info['U8148']['po']]

COLS = [450,865,1265,1668,1900,2085,2513,3078]
P0 = np.zeros((N,2))
for x in COLS:
    col = [d for d in chips if round(orig[d]['x'])==x]
    col.sort(key=lambda d:-orig[d]['y'])
    n = len(col)
    if n==0: continue
    gap = BODY_GAP if n>=4 else 10.0
    # 相对位置
    rel=[0.0]
    for i in range(1,n):
        rel.append(rel[-1] - (info[col[i-1]]['hy']+info[col[i]]['hy']+gap))
    # 顶部锚点: 保持原顶片y
    top_y = orig[col[0]]['y']
    ys = [top_y + r for r in rel]
    # 整体平移使焊盘在板内
    tops = [ys[i]+info[col[i]]['vh'] for i in range(n)]
    bots = [ys[i]-info[col[i]]['vh'] for i in range(n)]
    shift = 0.0
    if max(tops) > BY1-EDGE: shift -= max(tops)-(BY1-EDGE)
    if min(bots)+shift < BY0+EDGE: shift += (BY0+EDGE)-(min(bots)+shift)
    for i,d in enumerate(col):
        P0[idx[d]] = [orig[d]['x'], ys[i]+shift]

v0, det0 = count_viol(P0, True)
print(f'起点违规={v0}')
for dd in det0[:20]: print('  ',dd)

# 退火(P为float)
PW = 50.0
def cost(P): return soft(P) + count_viol(P)*PW

cur = P0.copy(); curc = cost(cur)
best = cur.copy(); bestc = curc; bestv = count_viol(cur)
random.seed(20260821); np.random.seed(20260821)
ITERS = 40000
T0, TE = 400.0, 1.0
for it in range(ITERS):
    T = T0*(TE/T0)**(it/ITERS)
    new = cur.copy()
    i = random.randrange(N)
    op = random.random()
    if op<0.55:
        new[i,0] += random.gauss(0,40); new[i,1] += random.gauss(0,40)
    elif op<0.85:
        new[i,0] += random.uniform(-150,150); new[i,1] += random.uniform(-150,150)
    else:
        # 对齐到最近列
        cc = min(COLS, key=lambda c:abs(new[i,0]-c))
        new[i,0] = cc + random.uniform(-20,20)
        new[i,1] = info[chips[i]]['ideal'] + random.uniform(-200,200)
    # clamp
    new[i,0] = min(BX1-EDGE-HW[i], max(BX0+EDGE+HW[i], new[i,0]))
    new[i,1] = min(BY1-EDGE-VH[i], max(BY0+EDGE+VH[i], new[i,1]))
    nc = cost(new)
    if nc < curc or random.random() < math.exp(min(0,(curc-nc)/T)):
        cur, curc = new, nc
        nv = count_viol(new)
        if nv < bestv or (nv==bestv and nc<bestc):
            best, bestc, bestv = new.copy(), nc, nv
    if bestv==0:
        break

print(f'退火完成 iter~ it={it} best_viol={bestv} best_cost={bestc:.0f}')
if bestv:
    v,det = count_viol(best,True)
    for dd in det[:25]: print('  REMAIN',dd)

out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(best[i,0]),1), y=round(float(best[i,1]),1),
                rot=info[d]['rot'], layer=info[d]['layer'])
json.dump(out, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', OUT)
# x聚类报告
srt = sorted(range(N), key=lambda i:best[i,0])
groups=[]; gg=[]
for i in srt:
    if gg and best[i,0]-best[gg[-1],0] > 200:
        groups.append(gg); gg=[]
    gg.append(i)
if gg: groups.append(gg)
print('=== 最终x聚类 + 相邻本体间隙 ===')
for g in groups:
    g.sort(key=lambda i:-best[i,1])
    seg=[]
    for a,b in zip(g,g[1:]):
        gap = abs(best[b,1]-best[a,1]) - (HY[a]+HY[b])
        seg.append(f'{chips[a]}/{chips[b]}={gap:.1f}')
    print(f'  x~{best[g[0],0]:.0f}: '+' '.join(seg))
