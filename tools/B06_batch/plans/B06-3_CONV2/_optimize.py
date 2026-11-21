#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 离线布局优化（模拟退火）。只改 U；固定对象不动；纯离线。
硬约束: 列内本体间隙 g>0, 焊盘不越界 H<=AVAIL, pad gap>=6(由 body gap 自动满足)。
软目标: 尽量大的列内间隙(集中短芯片制造大间隙列) + 排针对齐(列内按 idealY 排序,连接多靠左) + 强连接相邻。
"""
import json, random, math, collections, sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-3_CONV2_board.json'
MEAS = ROOT + '/tools/B06_batch/plans/B06-3_CONV2/_measure.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG = ROOT + '/tools/B06_batch/plans/B06-3_CONV2/_opt_debug.json'

b = json.load(open(BOARD, encoding='utf-8'))
meas = json.load(open(MEAS, encoding='utf-8'))
des_list = sorted(meas.keys())
idx = {d:i for i,d in enumerate(des_list)}
N = len(des_list)
COLX = [379.8, 796.2, 1206.3, 1601.0, 1995.8, 2390.6, 2780.2, 3149.1]
SIZES = [3,4,4,4,4,4,4,4]
AVAIL = 3228.3465 - 2*11.8
PTOP = -11.8

half = [meas[d]['half'] for d in des_list]
pup  = [meas[d]['pup'] for d in des_list]
pdn  = [meas[d]['pdn'] for d in des_list]
ideal= [meas[d]['ideal'] for d in des_list]
jn   = [meas[d]['jn'] for d in des_list]
conn = [meas[d]['connU'] for d in des_list]
L    = [meas[d]['L'] for d in des_list]

# 共享网络强度 (U-U)
comps = {c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
uset={d:set(p['net'] for p in comps[d]['pins'] if p['net'] and p['net'].upper() not in SKIP) for d in des_list}
SHARE=[[0]*N for _ in range(N)]
for i in range(N):
    for j in range(i+1,N):
        s=len(uset[des_list[i]]&uset[des_list[j]])
        SHARE[i][j]=SHARE[j][i]=s

def col_geom(seq):
    """返回 (base_H, g) ; g=(AVAIL-base)/(n-1)"""
    n=len(seq)
    base = half[seq[0]]+half[seq[-1]]+2*sum(half[k] for k in seq[1:-1])+pup[seq[0]]+pdn[seq[-1]]
    return base, (AVAIL-base)/(n-1)

def place(seq, g):
    ys=[]; y=PTOP-pup[seq[0]]; ys.append(y)
    for k in range(1,len(seq)):
        y -= (half[seq[k-1]]+half[seq[k]]+g)
        ys.append(y)
    return ys

def gap_bonus(g):
    if g<=0: return -5000.0*(0.001-g)
    if g>=8: return 100.0
    if g>=4: return 60.0
    if g>=2: return 30.0
    return 8.0 + g*4.0

def energy(state):
    cols, offs = state
    sc=0.0; gmin=1e9; plist={}
    for ci,seq in enumerate(cols):
        base,g=col_geom(seq)
        gmin=min(gmin,g)
        sc += gap_bonus(g)
        ys=place(seq,g)
        off=offs[ci]
        for k,ii in enumerate(seq):
            y=ys[k]+off
            plist[ii]=(ci,y)
            if ideal[ii] is not None:
                sc -= 0.010*abs(y-ideal[ii])
            # 连接多靠左
            sc += 0.05*jn[ii]*(7-ci)
    # 强连接相邻: 同列/相邻列且 y 接近
    for i in range(N):
        for j in range(i+1,N):
            s=SHARE[i][j]
            if not s: continue
            ci,yi=plist[i]; cj,yj=plist[j]
            dc=abs(ci-cj); dy=abs(yi-yj)
            cost=s*(dc*30 + dy*0.02)
            sc -= 0.05*cost
    sc += 5.0*min(0,gmin)  # 负间隙强惩罚微调
    return sc

def random_state():
    perm=list(range(N)); random.shuffle(perm)
    cols=[]; p=0
    for s in SIZES:
        cols.append(perm[p:p+s]); p+=s
    for seq in cols:
        seq.sort(key=lambda i: -(ideal[i] if ideal[i] is not None else -99999))
    return [cols,[0.0]*8]

def mutate(state):
    cols,offs=state
    cols=[list(c) for c in cols]; offs=list(offs)
    r=random.random()
    if r<0.55:
        # 两列间换片
        a,b=random.sample(range(8),2)
        ia=random.randrange(len(cols[a])); ib=random.randrange(len(cols[b]))
        cols[a][ia],cols[b][ib]=cols[b][ib],cols[a][ia]
        cols[a].sort(key=lambda i: -(ideal[i] if ideal[i] is not None else -99999))
        cols[b].sort(key=lambda i: -(ideal[i] if ideal[i] is not None else -99999))
    elif r<0.8:
        # 列内换序
        a=random.randrange(8)
        if len(cols[a])>=2:
            i,j=random.sample(range(len(cols[a])),2)
            cols[a][i],cols[a][j]=cols[a][j],cols[a][i]
    elif r<0.92:
        # 列内反转
        a=random.randrange(8); cols[a].reverse()
    else:
        # 垂直偏移微调 (仅 slack 大的列)
        a=random.randrange(8)
        base,g=col_geom(cols[a])
        slack=AVAIL-base
        offs[a]=random.uniform(-min(60,slack*0.5), min(60,slack*0.5))
    return [cols,offs]

def anneal(iters=400000):
    st=random_state(); cur=energy(st); best=cur; bestst=[ [list(c) for c in st[0]], list(st[1]) ]
    T0=200.0; T1=0.05
    for it in range(iters):
        T=T0*(T1/T0)**(it/iters)
        ns=mutate(st); ne=energy(ns)
        if ne>=cur or random.random()<math.exp((ne-cur)/T):
            st=ns; cur=ne
            if cur>best:
                best=cur; bestst=[[list(c) for c in st[0]],list(st[1])]
    return best,bestst

def main():
    random.seed(20261121)
    best=-1e18; bestst=None
    for run in range(6):
        s,st=anneal(300000)
        if s>best: best=s; bestst=st
        print(f'run{run} score={s:.1f} gmin={min(col_geom(c)[1] for c in st[0]):.2f}',flush=True)
    cols,offs=bestst
    # 输出布局
    layout={}
    print('\n=== 最终列方案 ===')
    for ci,seq in enumerate(cols):
        base,g=col_geom(seq)
        ys=place(seq,offs[ci])
        print(f'列{ci} x={COLX[ci]:.0f} n={len(seq)} baseH={base:.1f} gap={g:.2f} off={offs[ci]:.1f}')
        for k,ii in enumerate(seq):
            d=des_list[ii]
            layout[d]={'x':round(COLX[ci],2),'y':round(ys[k],2),'rot':90,'layer':1}
            print(f'   {d:7s} y={ys[k]:8.1f} ideal={(round(ideal[ii]) if ideal[ii] is not None else None)} L={L[ii]:.0f}')
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'score':best,'cols':[[des_list[i] for i in c] for c in cols],'offs':offs,
               'gaps':[col_geom(c)[1] for c in cols]},open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('\nwrote',OUT)

if __name__=='__main__':main()
