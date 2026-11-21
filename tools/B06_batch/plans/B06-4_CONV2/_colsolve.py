#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坐标下降列偏移求解: 固定8列分配, U8148 rot改0; 每列y间隙固定; 搜索每列整体y偏移消跨列冲突。"""
import json, re, math, collections, random, sys
import numpy as np

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
BY0, BY1 = -3228.3465, 0.0
EDGE = 11.8
GAP = 8.0

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800,254)

info = {}
for d,c in comps.items():
    if not d.startswith('U'): continue
    L,W = fpLW(c['fp']); rot=int(c.get('rot',0))%180
    po = [(p['x']-c['x'], p['y']-c['y'],
           max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5,
           p['net'] or '') for p in c['pins']]
    info[d] = dict(x=float(c['x']), y=float(c['y']), rot=int(c.get('rot',0)), layer=c.get('layer',1),
                   L=L, W=W, po=po,
                   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP))
    def dims(r):
        hy = L/2 if r==90 else W/2
        hx = W/2 if r==90 else L/2
        hw = max(abs(a)+rr for a,b,rr,n in po)
        vh = max(abs(b)+rr for a,b,rr,n in po)
        return hy,hx,hw,vh
    hy,hx,hw,vh = dims(rot)
    info[d].update(hy=hy,hx=hx,hw=hw,vh=vh)
    if d=='U8148':
        # rot 90->0: 先旋转焊盘偏移, 再算尺寸
        po2=[(-b,a,rr,n) for a,b,rr,n in po]
        info[d]['rot']=0
        info[d]['po']=po2
        hy2=W/2; hx2=L/2
        hw2=max(abs(a)+rr for a,b,rr,n in po2)
        vh2=max(abs(b)+rr for a,b,rr,n in po2)
        info[d].update(hy=hy2,hx=hx2,hw=hw2,vh=vh2)
chips = list(info)
N=len(chips)

# 排针 ideal y (列内排序用)
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
    ns = info[d]['nets'] & set(net_y)
    info[d]['ideal'] = sum(net_y[n] for n in ns)/len(ns) if ns else info[d]['y']
    info[d]['npin'] = len(ns)

COLS = [450,865,1265,1668,1900,2085,2513,3078]
assign = {x:[d for d in chips if round(info[d]['x'])==x] for x in COLS}
for x in COLS: assign[x].sort(key=lambda d:-info[d]['ideal'])

# 每列相对y(顶片=0), 间隙GAP
rel = {}; col_meta={}
for x in COLS:
    col=assign[x]
    if not col: continue
    y={}; v=0.0
    for i,d in enumerate(col):
        if i>0: v -= info[col[i-1]]['hy']+info[d]['hy']+GAP
        y[d]=v
    top,bot=col[0],col[-1]
    rel[x]=y
    # offset 范围: 顶焊盘<=-11.8, 底焊盘>=-3216.55
    lo = BY0+EDGE - (y[bot]-info[bot]['vh'])   # offset >= lo
    hi = BY1-EDGE - (y[top]+info[top]['vh'])   # offset <= hi
    col_meta[x]=(lo,hi)
    print(f'x={x} n={len(col)} rel_top={y[top]:.0f} rel_bot={y[bot]:.0f} offset∈[{lo:.0f},{hi:.0f}]')

# P from offsets
def build(off):
    P={}
    for x in COLS:
        if x not in rel: continue
        for d,y in rel[x].items():
            P[d]=(float(x), y+off[x])
    return P

def violations(P, det=False):
    v=0; D=[]
    for d in chips:
        x,y=P[d]
        if x-info[d]['hw']<EDGE-0.01 or x+info[d]['hw']>3937-EDGE+0.01 or \
           y-info[d]['vh']<BY0+EDGE-0.01 or y+info[d]['vh']>BY1-EDGE+0.01:
            v+=1; D.append((d,'edge'))
    for i in range(N):
        a=chips[i]; ax,ay=P[a]
        for k in range(i+1,N):
            b=chips[k]; bx,by=P[b]
            dx=abs(bx-ax); dy=abs(by-ay)
            ox=info[a]['hx']+info[b]['hx']-dx; oy=info[a]['hy']+info[b]['hy']-dy
            if ox>0 and oy>0 and ox*oy>4:
                v+=1; D.append((a,b,'body',round(ox*oy))); continue
            if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6: continue
            if info[a]['nets']&info[b]['nets']: continue
            hit=False
            for pa in info[a]['po']:
                for pb in info[b]['po']:
                    if pa[3] and pb[3] and pa[3]==pb[3]: continue
                    if (ax+pa[0]-bx-pb[0])**2+(ay+pa[1]-by-pb[1])**2 < (pa[2]+pb[2]+6)**2:
                        hit=True;break
                if hit:break
            if hit: v+=1; D.append((a,b,'pad'))
    return (v,D) if det else v

# 初始 offset: 让每列顶片接近原板顶片y
off={}
for x in COLS:
    if x not in rel: continue
    top=assign[x][0]
    anchor = info[top]['y'] - rel[x][top]
    lo,hi=col_meta[x]
    off[x]=min(hi,max(lo,anchor))
P=build(off)
print('\n初始违规=',violations(P))
for dd in violations(P,True)[1][:20]: print('  ',dd)

# 坐标下降 + 随机搜索列偏移
def col_viol(P,x):
    """只统计涉及列x的违规数"""
    v=0
    for d in chips:
        if P[d][0]!=x: continue
        xx,yy=P[d]
        if xx-info[d]['hw']<EDGE-0.01 or xx+info[d]['hw']>3937-EDGE+0.01 or \
           yy-info[d]['vh']<BY0+EDGE-0.01 or yy+info[d]['vh']>BY1-EDGE+0.01: v+=1
    for i in range(N):
        a=chips[i]
        for k in range(i+1,N):
            b=chips[k]
            if P[a][0]!=x and P[b][0]!=x: continue
            ax,ay=P[a]; bx,by=P[b]; dx=abs(bx-ax); dy=abs(by-ay)
            ox=info[a]['hx']+info[b]['hx']-dx; oy=info[a]['hy']+info[b]['hy']-dy
            if ox>0 and oy>0 and ox*oy>4: v+=1; continue
            if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6: continue
            if info[a]['nets']&info[b]['nets']: continue
            hit=False
            for pa in info[a]['po']:
                for pb in info[b]['po']:
                    if pa[3] and pb[3] and pa[3]==pb[3]: continue
                    if (ax+pa[0]-bx-pb[0])**2+(ay+pa[1]-by-pb[1])**2<(pa[2]+pb[2]+6)**2:
                        hit=True;break
                if hit:break
            if hit: v+=1
    return v

random.seed(20260821)
best_off=dict(off); best_P=build(off); best_v=violations(off and best_P)
# 迭代优化: 每轮对每列在其范围内搜索最优offset
for rnd in range(60):
    improved=False
    for x in COLS:
        if x not in rel: continue
        lo,hi=col_meta[x]
        cur=off[x]
        # 候选offset: 网格 + 原值
        cands=[cur]
        step=20
        cands += [cur+d for d in range(-step*6,step*6+1,step)]
        cands += [lo,hi, (lo+hi)/2]
        cands=[c for c in cands if lo-1e-6<=c<=hi+1e-6]
        bestc=cur; bestcv=col_viol(build({**off,x:cur}),x)
        for c in cands:
            off[x]=c
            cv=col_viol(build(off),x)
            if cv<bestcv: bestcv=cv; bestc=c
        off[x]=bestc
    P=build(off); v=violations(P)
    if v<best_v: best_v=v; best_off=dict(off); best_P=P; improved=True
    if rnd<3 or v==0: print(f'轮{rnd}: 违规={v}')
    if v==0: break

print('\n最终违规=',best_v)
if best_v:
    for dd in violations(best_P,True)[1][:30]: print('  REMAIN',dd)

out={}
for d in chips:
    x,y=best_P[d]
    out[d]=dict(x=round(x,1),y=round(y,1),rot=info[d]['rot'],layer=info[d]['layer'])
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
print('=== 每列相邻本体间隙 ===')
for x in COLS:
    col=sorted(assign[x], key=lambda d:-best_P[d][1])
    seg=[]
    for a,b in zip(col,col[1:]):
        g=abs(best_P[b][1]-best_P[a][1])-(info[a]['hy']+info[b]['hy'])
        seg.append(f'{a}/{b}={g:.1f}')
    print(f' x={x}: '+' '.join(seg))
