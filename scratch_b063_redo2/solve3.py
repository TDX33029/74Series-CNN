#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做求解器 v3: 非均匀列间距 + 模拟退火, 纯离线。"""
import json, random, math, re, os
from collections import defaultdict
import numpy as np

ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG=ROOT+'/scratch_b063_redo2/solve_debug.json'
V1=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout_v1_failed.json'
b=json.load(open(BOARD,encoding='utf-8'))
comps=[c for c in b['comps'] if c.get('des')]
C={c['des']:c for c in comps}
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
outline=[float(x) for x in next(o for o in b['outline'] if o.get('polygon') and o['polygon'][0]=='R')['polygon'][1:]]
X0,YT,Wd,H=outline[0],outline[1],outline[2],outline[3]
X1=X0+Wd;Y0,Y1=-H,0.0
EDGE=11.8;CLEAR=6.0;THSMD_MIN=25.0

netidx={}
def nid(n):
    if not n:return 0
    if n not in netidx:netidx[n]=len(netidx)+1
    return netidx[n]
fix1=[]
for c in comps:
    if c['des'].startswith('U') or c.get('layer')!=1:continue
    for p in c.get('pins',[]):
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        fix1.append((float(p['x']),float(p['y']),r,nid(p.get('net'))))
FX=np.array([p[0] for p in fix1]);FY=np.array([p[1] for p in fix1]);FR=np.array([p[2] for p in fix1]);FN=np.array([p[3] for p in fix1])
smd=[]
for c in comps:
    if c.get('layer')==2 and c['des'].startswith(('Q','R')):
        for p in c.get('pins',[]):
            pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
            smd.append((float(p['x']),float(p['y']),r,nid(p.get('net'))))
SX=np.array([p[0] for p in smd]);SY=np.array([p[1] for p in smd]);SR=np.array([p[2] for p in smd]);SN=np.array([p[3] for p in smd])

des_list=sorted([c['des'] for c in comps if c['des'].startswith('U')]);N=len(des_list)
didx={d:i for i,d in enumerate(des_list)}
half={};pup={};pdn={};ideal={};jn={};typ={};pad_dx={};pad_dy={};pad_r={};pad_n={}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
J=next(c for c in comps if c['des'].startswith('J') and not c['des'].startswith('LED'))
net_y=defaultdict(list)
for p in J['pins']:
    if p['net'] and p['net'].upper() not in SKIP:net_y[p['net']].append(float(p['y']))
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
for d in des_list:
    c=C[d];L,Wd2=fpLW(c['fp']);half[d]=L/2;typ[d]=c['fp']
    dxs=[];dys=[];rs=[];ns=[];pu=pd=0.0
    for p in c['pins']:
        dx=float(p['x'])-c['x'];dy=float(p['y'])-c['y']
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        dxs.append(dx);dys.append(dy);rs.append(r);ns.append(nid(p.get('net')))
        pu=max(pu,dy+r);pd=max(pd,-dy+r)
    pad_dx[d]=np.array(dxs);pad_dy[d]=np.array(dys);pad_r[d]=np.array(rs);pad_n[d]=np.array(ns)
    pup[d]=pu;pdn[d]=pd
    jns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    jn[d]=len(jns);ideal[d]=sum(net_y[n] for n in jns)/len(jns) if jns else None
netsets={d:set(p['net'] for p in C[d]['pins'] if p['net'] and p['net'].upper() not in SKIP) for d in des_list}
SHARE=np.zeros((N,N),dtype=int)
for i in range(N):
    for j in range(i+1,N):
        s=len(netsets[des_list[i]]&netsets[des_list[j]]);SHARE[i,j]=SHARE[j,i]=s

SIZES=[3,4,3,4,3,4,3,4,3];NCOL=len(SIZES)
XLEFT=380.0; XRIGHT_MAX=3200.0; GMAX=385.0; GMIN=335.0
WS=np.array([fpLW(typ[d])[1] for d in des_list]);HL=np.array([half[d] for d in des_list])
# 静态
PDu=np.concatenate([np.full(len(pad_dx[d]),didx[d]) for d in des_list])
ARu=np.concatenate([pad_r[d] for d in des_list]);ANu=np.concatenate([pad_n[d] for d in des_list])
FD=np.full(len(fix1),-1)
PDA=np.concatenate([PDu,FD]);ARA=np.concatenate([ARu,FR]);ANA=np.concatenate([ANu,FN])
I,JJ=np.triu_indices(len(PDA),1)
EL=(PDA[I]!=PDA[JJ])&~((ANA[I]>0)&(ANA[JJ]>0)&(ANA[I]==ANA[JJ]))
EI=I[EL];EJ=JJ[EL];RS=ARA[EI]+ARA[EJ];RS6=(RS+CLEAR)**2
THEL=~((ANu[:,None]>0)&(SN[None,:]>0)&(ANu[:,None]==SN[None,:]))
RTH=ARu[:,None]+SR[None,:];RTH2=RTH*RTH

def build(cols,colx):
    ypos=[0.0]*N;xpos=[0.0]*N;gaps=[]
    for ci,seq0 in enumerate(cols):
        seq=[des_list[k] for k in seq0];n=len(seq)
        base=sum(half[d] for d in seq);TARGET=10.0
        need=base+(n-1)*TARGET+pup[seq[0]]+pdn[seq[-1]];avail=(Y1-Y0)-2*EDGE
        g=TARGET if need<=avail else (avail-base-pup[seq[0]]-pdn[seq[-1]])/(n-1)
        gaps.append(g)
        off=-55.0 if n==3 else 0.0
        y=Y1-EDGE-pup[seq[0]]+off
        for k,d in enumerate(seq):
            if k>0:y-=(half[seq[k-1]]+half[d]+g)
            i=didx[d];ypos[i]=y;xpos[i]=colx[ci]
    return np.array(ypos),np.array(xpos),gaps

def evaluate(cols,colx,detail=False):
    ypos,xpos,gaps=build(cols,colx)
    PX=np.concatenate([xpos[didx[d]]+pad_dx[d] for d in des_list])
    PY=np.concatenate([ypos[didx[d]]+pad_dy[d] for d in des_list])
    AX=np.concatenate([PX,FX]);AY=np.concatenate([PY,FY])
    dx=AX[EI]-AX[EJ];dy=AY[EI]-AY[EJ];d2=dx*dx+dy*dy
    vs=int(np.sum(d2<RS6))
    vb=int(np.sum(PX-ARu<X0+EDGE)+np.sum(PX+ARu>X1-EDGE)+np.sum(PY-ARu<Y0+EDGE)+np.sum(PY+ARu>Y1-EDGE))
    vbo=0
    for i in range(N):
        ax1=xpos[i]-WS[i]/2;ax2=xpos[i]+WS[i]/2;ay1=ypos[i]-HL[i];ay2=ypos[i]+HL[i]
        for j in range(i+1,N):
            bx1=xpos[j]-WS[j]/2;bx2=xpos[j]+WS[j]/2;by1=ypos[j]-HL[j];by2=ypos[j]+HL[j]
            ox=min(ax2,bx2)-max(ax1,bx1);oy=min(ay2,by2)-max(ay1,by1)
            if ox>0 and oy>0 and ox*oy>4:vbo+=1
    td=PX[:,None]-SX[None,:];tdy=PY[:,None]-SY[None,:];t2=td*td+tdy*tdy
    vt=int(np.sum((t2<RTH2)&THEL))
    hard=vs*400+vb*400+vbo*400+vt*2000
    over=max(0.0,colx[-1]-XRIGHT_MAX)
    hard+=over*200
    gs=0.0
    for g in gaps:
        if g>=9:gs+=60
        elif g>=8:gs+=50
        elif g>=6:gs+=25
        elif g>=4:gs+=5
        else:gs-=100*(4-g)
    align=-(0.015*sum(abs(ypos[didx[d]]-ideal[d]) for d in des_list if ideal[d] is not None))
    for ci,seq in enumerate(cols):
        for i in seq:align+=0.06*jn[des_list[i]]*(NCOL-1-ci)
    for ci,seq in enumerate(cols):
        for i in seq:
            for j in seq:
                if i<j and SHARE[i,j]:align-=0.0008*SHARE[i,j]*abs(ypos[i]-ypos[j])
    if detail:
        t2m=np.where(THEL,t2,1e18);k=int(np.argmin(t2m));ii,jj=np.unravel_index(k,t2m.shape)
        mint=float(np.sqrt(t2[ii,jj])-RTH[ii,jj])
        k2=int(np.argmin(d2));mins=float(np.sqrt(max(d2[k2],0))-RS[k2])
        return -hard+gs+align,dict(vs=vs,vb=vb,vbo=vbo,vt=vt,mint=round(mint,2),mins=round(mins,2),
                                   gaps=[round(x,2) for x in gaps],hard=round(hard,1),colx=[round(x,1) for x in colx])
    return -hard+gs+align

def colx_of(gaps):
    cx=[XLEFT]
    for g in gaps:cx.append(cx[-1]+g)
    return np.array(cx)

def v1_state():
    v1=json.load(open(V1,encoding='utf-8'))
    xs=sorted(set(round(v['x']) for v in v1.values()))
    cols=[[] for _ in range(NCOL)]
    for d,v in v1.items():cols[xs.index(round(v['x']))].append(didx[d])
    for c in cols:c.sort(key=lambda i:-(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
    return cols

def rnd_state():
    perm=list(range(N));random.shuffle(perm);cols=[];p=0
    for s in SIZES:
        seq=sorted(perm[p:p+s],key=lambda i:-(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
        cols.append(seq);p+=s
    return cols

def mutate(state):
    cols,gaps=state;cols=[list(c) for c in cols];gaps=list(gaps)
    r=random.random()
    if r<0.6:
        a,bb=random.sample(range(NCOL),2)
        ia=random.randrange(len(cols[a]));ib=random.randrange(len(cols[bb]))
        cols[a][ia],cols[bb][ib]=cols[bb][ib],cols[a][ia]
        for c in (a,bb):cols[c].sort(key=lambda i:-(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
    elif r<0.8:
        a=random.randrange(NCOL);i,j2=random.sample(range(len(cols[a])),2)
        cols[a][i],cols[a][j2]=cols[a][j2],cols[a][i]
    else:
        k=random.randrange(len(gaps));gaps[k]=min(GMAX,max(GMIN,gaps[k]+random.uniform(-12,12)))
        # 归一化: 若总和超限, 从其他gap扣
        while sum(gaps)>XRIGHT_MAX-XLEFT:
            cand=[i for i in range(len(gaps)) if gaps[i]>GMIN]
            if not cand:break
            k2=random.choice(cand)
            gaps[k2]-=1
    return cols,gaps

def anneal(iters,state0,seed):
    random.seed(seed)
    st=state0;cur=evaluate(st[0],colx_of(st[1]));best=cur;bst=( [list(c) for c in st[0]],list(st[1]))
    T0,T1=300.0,0.05
    for it in range(iters):
        T=T0*(T1/T0)**(it/iters)
        ns=mutate(st);ne=evaluate(ns[0],colx_of(ns[1]))
        if ne>=cur or random.random()<math.exp((ne-cur)/T):
            st=ns;cur=ne
            if cur>best:best=cur;bst=([list(c) for c in st[0]],list(st[1]))
    return best,bst

def main():
    g0=[(XRIGHT_MAX-XLEFT)/NCOL_GAP for _ in range(NCOL-1)] if False else [(3200.0-XLEFT)/8]*8
    # 初值: 略小于上限, 留余量
    g0=[351.0]*8
    v1s=v1_state()
    best=-1e18;bst=None
    for run in range(10):
        st0=(v1s if run%2==0 else rnd_state(), list(g0))
        s,st=anneal(12000,st0,seed=run*131+7)
        o,info=evaluate(st[0],colx_of(st[1]),detail=True)
        print(f'run{run} obj={s:.1f} hard={info["hard"]:.0f} V={info["vs"]},{info["vb"]},{info["vbo"]},{info["vt"]} '
              f'minTH={info["mint"]:.1f} minSame={info["mins"]:.1f} right={info["colx"][-1]:.0f}',flush=True)
        if s>best:best=s;bst=st
    o,info=evaluate(bst[0],colx_of(bst[1]),detail=True)
    print('\nBEST obj',round(best,1),info)
    ypos,xpos,gaps=build(bst[0],colx_of(bst[1]))
    layout={}
    for ci,seq0 in enumerate(bst[0]):
        for k in seq0:
            layout[des_list[k]]={'x':round(float(xpos[k]),2),'y':round(float(ypos[k]),2),'rot':90,'layer':1}
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'obj':best,'info':info,'cols':[[des_list[i] for i in c] for c in bst[0]],
               'gaps':bst[1],'colx':colx_of(bst[1]).tolist()},open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)
if __name__=='__main__':main()
