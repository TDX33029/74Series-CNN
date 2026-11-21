#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 9列确定性布局 + 模拟退火(分配/排序)。
列间距345mil；3片列下移55mil(留60mil slack)实现跨列焊盘y相位差,
4片列top-anchor填满板高。相位差55 >= 焊盘间隙所需42mil。
"""
import json, random, math

ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
MEAS=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_measure.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_opt_debug.json'

b=json.load(open(BOARD,encoding='utf-8'))
meas=json.load(open(MEAS,encoding='utf-8'))
des_list=sorted(meas.keys()); N=len(des_list)
SIZES=[3,4,3,4,3,4,3,4,3]
X0,DX=359.0,345.0
COLX=[X0+i*DX for i in range(9)]
AVAIL=3228.3465-2*11.8
PTOP=-11.8
SLACK3=60.0
OFF3=-55.0
OFF4=0.0

half=[meas[d]['half'] for d in des_list]
pup =[meas[d]['pup'] for d in des_list]
pdn =[meas[d]['pdn'] for d in des_list]
ideal=[meas[d]['ideal'] for d in des_list]
jn  =[meas[d]['jn'] for d in des_list]
L   =[meas[d]['L'] for d in des_list]
comps={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
uset={d:set(p['net'] for p in comps[d]['pins'] if p['net'] and p['net'].upper() not in SKIP) for d in des_list}
SHARE=[[0]*N for _ in range(N)]
for i in range(N):
    for j in range(i+1,N):
        s=len(uset[des_list[i]]&uset[des_list[j]]); SHARE[i][j]=SHARE[j][i]=s

def col_geom(seq):
    n=len(seq)
    base=half[seq[0]]+half[seq[-1]]+2*sum(half[k] for k in seq[1:-1])+pup[seq[0]]+pdn[seq[-1]]
    g=((AVAIL-base-SLACK3)/2 if n==3 else (AVAIL-base)/3)
    return base,g

def place(seq,g,off):
    ys=[];y=PTOP-pup[seq[0]]+off;ys.append(y)
    for k in range(1,len(seq)):
        y-=(half[seq[k-1]]+half[seq[k]]+g);ys.append(y)
    return ys

def gap_bonus(g):
    if g<=0:return -8000.0*(0.001-g)
    if g>=8:return 100.0
    if g>=4:return 60.0
    return 10.0+g*6.0

def energy(state):
    cols=state
    sc=0.0;gmin=1e9;ylist={}
    for ci,seq in enumerate(cols):
        base,g=col_geom(seq);gmin=min(gmin,g);sc+=gap_bonus(g)
        off=(OFF3 if len(seq)==3 else OFF4)
        ys=place(seq,g,off)
        for k,ii in enumerate(seq):
            y=ys[k];ylist[ii]=(ci,y)
            if ideal[ii] is not None:sc-=0.008*abs(y-ideal[ii])
            sc+=0.06*jn[ii]*(8-ci)
    for i in range(N):
        for j in range(i+1,N):
            s=SHARE[i][j]
            if s:
                ci,yi=ylist[i];cj,yj=ylist[j]
                sc-=0.03*s*(abs(ci-cj)*30+abs(yi-yj)*0.02)
    sc+=5.0*min(0,gmin)
    return sc

def random_state():
    perm=list(range(N));random.shuffle(perm)
    cols=[];p=0
    for s in SIZES:
        seq=sorted(perm[p:p+s],key=lambda i:-(ideal[i] if ideal[i] is not None else -99999))
        cols.append(seq);p+=s
    return cols

def mutate(state):
    cols=[list(c) for c in state]
    r=random.random()
    if r<0.6:
        a,b=random.sample(range(9),2)
        ia=random.randrange(len(cols[a]));ib=random.randrange(len(cols[b]))
        cols[a][ia],cols[b][ib]=cols[b][ib],cols[a][ia]
        for c in (a,b):cols[c].sort(key=lambda i:-(ideal[i] if ideal[i] is not None else -99999))
    elif r<0.85:
        a=random.randrange(9);i,j=random.sample(range(len(cols[a])),2)
        cols[a][i],cols[a][j]=cols[a][j],cols[a][i]
    else:
        a=random.randrange(9);cols[a].reverse()
    return cols

def anneal(iters):
    st=random_state();cur=energy(st);best=cur;bestst=[list(c) for c in st]
    T0=300.0;T1=0.05
    for it in range(iters):
        T=T0*(T1/T0)**(it/iters)
        ns=mutate(st);ne=energy(ns)
        if ne>=cur or random.random()<math.exp((ne-cur)/T):
            st=ns;cur=ne
            if cur>best:best=cur;bestst=[list(c) for c in st]
    return best,bestst

def main():
    random.seed(20261121)
    best=-1e18;bestcols=None
    for run in range(12):
        s,st=anneal(120000)
        if s>best:best=s;bestcols=st
        print(f'run{run} score={s:.1f} gmin={min(col_geom(c)[1] for c in st):.2f}',flush=True)
    layout={};gaps=[]
    print('\n=== 最终9列方案 ===')
    for ci,seq in enumerate(bestcols):
        base,g=col_geom(seq);gaps.append(g)
        off=(OFF3 if len(seq)==3 else OFF4)
        ys=place(seq,g,off)
        print(f'列{ci} x={COLX[ci]:.0f} n={len(seq)} baseH={base:.1f} gap={g:.2f} off={off}'
              f' topPad={ys[0]+pup[seq[0]]:.1f} botPad={ys[-1]-pdn[seq[-1]]:.1f}')
        for k,ii in enumerate(seq):
            d=des_list[ii]
            layout[d]={'x':round(COLX[ci],2),'y':round(ys[k],2),'rot':90,'layer':1}
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'score':best,'cols':[[des_list[i] for i in c] for c in bestcols],'gaps':gaps,'colx':COLX},
              open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('\nwrote',OUT,'gaps=',[round(x,2) for x in gaps])

if __name__=='__main__':main()
