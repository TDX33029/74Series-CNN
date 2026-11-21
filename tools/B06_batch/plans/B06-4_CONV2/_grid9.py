#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""均匀9列布局: 全部rot90窄体; 装箱使每列need_h<=可用; 列内按理想y排序; 零违规。"""
import json, re, math, collections, random, sys

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
BY0, BY1 = -3228.3465, 0.0
EDGE = 11.8
AVAIL = (BY1-EDGE)-(BY0+EDGE)   # 3204.75
GAP = 10.0

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800,254)

info={}
for d,c in comps.items():
    if not d.startswith('U'): continue
    L,W=fpLW(c['fp'])
    rot=90  # 全部窄体
    po=[(p['x']-c['x'], p['y']-c['y'],
         max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5,
         p['net'] or '') for p in c['pins']]
    hy=L/2; hx=W/2
    hw=max(abs(a)+r for a,b,r,n in po)
    vh=max(abs(b)+r for a,b,r,n in po)
    info[d]=dict(x=float(c['x']),y=float(c['y']),rot=rot,layer=c.get('layer',1),
                 L=L,W=W,hy=hy,hx=hx,hw=hw,vh=vh,po=po,
                 nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP))
chips=list(info)

j=next(c for c in board['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
    ns=info[d]['nets']&set(net_y)
    info[d]['ideal']=sum(net_y[n] for n in ns)/len(ns) if ns else info[d]['y']
    info[d]['npin']=len(ns)

# 9列, x 400..3150 (间距344), rot90最大hw~343, 400-343=57>11.8; 3150+343=3493<3540(背面带)
COLS=[400,744,1088,1432,1776,2120,2464,2808,3152]
# hw 最大的片必须检查是否越界/侵入背面带
MAXHW=max(info[d]['hw'] for d in chips)
print('MAX hw=',round(MAXHW,1))

def need_h(col):
    if not col: return 0
    body=sum(info[col[i]]['hy']+info[col[i+1]]['hy'] for i in range(len(col)-1))+GAP*(len(col)-1)
    return body+info[col[0]]['vh']+info[col[-1]]['vh']

# 装箱: 按 L 降序 LPT 到 need_h 最小且不超的列
assign={x:[] for x in COLS}
order=sorted(chips,key=lambda d:-info[d]['L'])
for d in order:
    bestx=None;besth=None
    for x in COLS:
        trial=assign[x]+[d]
        # 排序以正确计算顶底vh
        trial.sort(key=lambda dd:-info[dd]['ideal'])
        nh=need_h(trial)
        if nh>AVAIL-2: continue
        if besth is None or nh<besth: besth=nh;bestx=x
    if bestx is None:
        print(f'放不下 {d} L={info[d]["L"]:.0f}');sys.exit(1)
    assign[bestx].append(d)

# 局部搜索: 减少最大need_h
def maxload(): return max(need_h(v) for v in assign.values())
for it in range(5000):
    mx=max(range(len(COLS)),key=lambda i:need_h(assign[COLS[i]]))
    src=COLS[mx]
    if need_h(assign[src])<=AVAIL-2: break
    moved=False
    for d in list(assign[src]):
        for x in COLS:
            if x==src:continue
            a=[dd for dd in assign[src] if dd!=d];b=assign[x]+[d]
            a.sort(key=lambda dd:-info[dd]['ideal']);b.sort(key=lambda dd:-info[dd]['ideal'])
            if need_h(a)<=AVAIL-2 and need_h(b)<=AVAIL-2:
                assign[src]=a;assign[x]=b;moved=True;break
        if moved:break
    if not moved:break

print('=== 9列装箱 ===')
for x in COLS:
    print(f'x={x} n={len(assign[x])} need_h={need_h(assign[x]):.0f} '+' '.join(assign[x]))
print('max need_h=',round(maxload(),1),'AVAIL=',round(AVAIL,1))

# 排布: 每列按ideal排序, 间隙GAP, 顶焊盘贴板上边
P={}
for x in COLS:
    col=sorted(assign[x],key=lambda d:-info[d]['ideal'])
    if not col:continue
    y={};v=0.0
    for i,d in enumerate(col):
        if i>0:v-=info[col[i-1]]['hy']+info[d]['hy']+GAP
        y[d]=v
    top=col[0]
    anchor=(BY1-EDGE-6)-info[top]['vh']
    for d in col:P[d]=(float(x),y[d]+anchor)

def violations(det=False):
    v=0;D=[]
    for d in chips:
        x,y=P[d]
        if x-info[d]['hw']<EDGE-0.01 or x+info[d]['hw']>3937-EDGE+0.01 or \
           y-info[d]['vh']<BY0+EDGE-0.01 or y+info[d]['vh']>BY1-EDGE+0.01:
            v+=1;D.append((d,'edge'))
    for i in range(len(chips)):
        a=chips[i];ax,ay=P[a]
        for k in range(i+1,len(chips)):
            b=chips[k];bx,by=P[b]
            dx=abs(bx-ax);dy=abs(by-ay)
            ox=info[a]['hx']+info[b]['hx']-dx;oy=info[a]['hy']+info[b]['hy']-dy
            if ox>0 and oy>0 and ox*oy>4:
                v+=1;D.append((a,b,'body',round(ox*oy)));continue
            if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6:continue
            if info[a]['nets']&info[b]['nets']:continue
            hit=False
            for pa in info[a]['po']:
                for pb in info[b]['po']:
                    if pa[3] and pb[3] and pa[3]==pb[3]:continue
                    if (ax+pa[0]-bx-pb[0])**2+(ay+pa[1]-by-pb[1])**2<(pa[2]+pb[2]+6)**2:
                        hit=True;break
                if hit:break
            if hit:v+=1;D.append((a,b,'pad'))
    return (v,D) if det else v

print('\n违规数=',violations())
for dd in violations(True)[1][:30]:print('  ',dd)

out={}
for d in chips:
    x,y=P[d]
    out[d]=dict(x=round(x,1),y=round(y,1),rot=info[d]['rot'],layer=info[d]['layer'])
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
print('=== 每列相邻本体间隙 ===')
for x in COLS:
    col=sorted(assign[x],key=lambda d:-P[d][1])
    seg=[]
    for a,b in zip(col,col[1:]):
        g=abs(P[b][1]-P[a][1])-(info[a]['hy']+info[b]['hy'])
        seg.append(f'{a}/{b}={g:.1f}')
    print(f' x={x}: '+' '.join(seg))
