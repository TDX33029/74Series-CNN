#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做布局求解器 v2 (numpy加速, 纯离线)。
目标: 31片U全部x<=3190; strict_check_all 全部0; 列内本体间隙>=8mil; 固定对象不动。
"""
import json, random, math, re
from collections import defaultdict
import numpy as np

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-3_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG = ROOT + '/scratch_b063_redo2/solve_debug.json'

b = json.load(open(BOARD, encoding='utf-8'))
comps = [c for c in b['comps'] if c.get('des')]
C = {c['des']: c for c in comps}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

outline = None
for o in b.get('outline', []):
    if o.get('polygon') and o['polygon'][0] == 'R':
        outline = [float(x) for x in o['polygon'][1:]]
X0, YT, Wd, H = outline[0], outline[1], outline[2], outline[3]
X1 = X0 + Wd; Y0, Y1 = -H, 0.0
EDGE = 11.8; CLEAR = 6.0; THSMD_MIN = 25.0

# net -> idx
netidx = {'-': 0}
def nid(net):
    if not net: return 0
    if net not in netidx: netidx[net] = len(netidx)
    return netidx[net]

# 固定层1焊盘
fix1 = []
for c in comps:
    if c['des'].startswith('U'): continue
    if c.get('layer') != 1: continue
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        fix1.append((float(p['x']), float(p['y']), r, nid(p.get('net')), c['des']))
FX = np.array([p[0] for p in fix1]); FY = np.array([p[1] for p in fix1])
FR = np.array([p[2] for p in fix1]); FN = np.array([p[3] for p in fix1])
FD = np.full(len(fix1), -1)  # 固定对象统一id=-1: 固定-固定/同U跳过, U-固定参与检查
# smd (Q/R/RP)
smd = []
for c in comps:
    if c.get('layer') == 2 and c['des'].startswith(('Q','R')):
        for p in c.get('pins', []):
            pa = p.get('pad') or []
            r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
            smd.append((float(p['x']), float(p['y']), r, nid(p.get('net'))))
SX = np.array([p[0] for p in smd]); SY = np.array([p[1] for p in smd])
SR = np.array([p[2] for p in smd]); SN = np.array([p[3] for p in smd])

des_list = sorted([c['des'] for c in comps if c['des'].startswith('U')])
N = len(des_list)
didx = {d: i for i, d in enumerate(des_list)}
half = {}; pup = {}; pdn = {}; ideal = {}; jn = {}; typ = {}
pad_dx = {}; pad_dy = {}; pad_r = {}; pad_n = {}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
J = next(c for c in comps if c['des'].startswith('J') and not c['des'].startswith('LED'))
net_y = defaultdict(list)
for p in J['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        net_y[p['net']].append(float(p['y']))
net_y = {n: sum(v)/len(v) for n, v in net_y.items()}
for d in des_list:
    c = C[d]; L, Wd2 = fpLW(c.get('fp'))
    half[d] = L/2; typ[d] = c['fp']
    dxs=[]; dys=[]; rs=[]; ns=[]; pu=pd=0.0
    for p in c['pins']:
        dx = float(p['x'])-c['x']; dy = float(p['y'])-c['y']
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        dxs.append(dx); dys.append(dy); rs.append(r); ns.append(nid(p.get('net')))
        pu = max(pu, dy+r); pd = max(pd, -dy+r)
    pad_dx[d]=np.array(dxs); pad_dy[d]=np.array(dys)
    pad_r[d]=np.array(rs); pad_n[d]=np.array(ns)
    pup[d]=pu; pdn[d]=pd
    jns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    jn[d]=len(jns); ideal[d]=sum(net_y[n] for n in jns)/len(jns) if jns else None

uset = {d: set(p[3] for p in [(nid(x),) for x in []]) for d in des_list}
# 共享网络(软目标)
netsets = {d: set(p['net'] for p in C[d]['pins'] if p['net'] and p['net'].upper() not in SKIP) for d in des_list}
SHARE = np.zeros((N,N),dtype=int)
for i in range(N):
    for j in range(i+1,N):
        s=len(netsets[des_list[i]]&netsets[des_list[j]])
        SHARE[i,j]=SHARE[j,i]=s

SIZES = [3,4,3,4,3,4,3,4,3]
NCOL = len(SIZES)
BASE_LEFT = 290.0
BASE_DX = (3160.0-290.0)/8.0
def colx_list(dx): return [BASE_LEFT+i*(BASE_DX if dx is None else dx) for i in range(NCOL)]

def build(cols, colx):
    ypos = [0.0]*N; xpos = [0.0]*N; gaps=[]
    for ci, seq0 in enumerate(cols):
        seq = [des_list[k] for k in seq0]
        n=len(seq); base=sum(half[d] for d in seq)
        TARGET=10.0
        need=base+(n-1)*TARGET+pup[seq[0]]+pdn[seq[-1]]
        avail=(Y1-Y0)-2*EDGE
        g=TARGET if need<=avail else (avail-base-pup[seq[0]]-pdn[seq[-1]])/(n-1)
        gaps.append(g)
        off=-55.0 if n==3 else 0.0
        y=Y1-EDGE-pup[seq[0]]+off
        for k,d in enumerate(seq):
            if k>0: y-=(half[seq[k-1]]+half[d]+g)
            i=didx[d]; ypos[i]=y; xpos[i]=colx[ci]
    return np.array(ypos), np.array(xpos), gaps

# 静态结构预计算(相对偏移/网络固定)
PD_all=[]; AR_all=[]; AN_all=[]
for d in des_list:
    PD_all.append(np.full(len(pad_dx[d]), didx[d])); AR_all.append(pad_r[d]); AN_all.append(pad_n[d])
PD_u=np.concatenate(PD_all); AR_u=np.concatenate(AR_all); AN_u=np.concatenate(AN_all)
PD_all=np.concatenate([PD_u,FD]); AR_all=np.concatenate([AR_u,FR]); AN_all=np.concatenate([AN_u,FN])
Mtot=len(PD_all)
TRI_I,TRI_J=np.triu_indices(Mtot,1)
ELIG=(PD_all[TRI_I]!=PD_all[TRI_J]) & ~((AN_all[TRI_I]>0)&(AN_all[TRI_J]>0)&(AN_all[TRI_I]==AN_all[TRI_J]))
EI=TRI_I[ELIG]; EJ=TRI_J[ELIG]
Rsum_elig=AR_all[EI]+AR_all[EJ]
# TH-SMD 静态掩码
TH_ELIG=~((AN_u[:,None]>0)&(SN[None,:]>0)&(AN_u[:,None]==SN[None,:]))
Rth=(AR_u[:,None]+SR[None,:]); Rth2=(Rth+THSMD_MIN)**2
WS=np.array([fpLW(typ[d])[1] for d in des_list])
HL=np.array([half[d] for d in des_list])

def evaluate(cols, colx, detail=False):
    ypos, xpos, gaps = build(cols, colx)
    PX=[]; PY=[]
    for d in des_list:
        i=didx[d]
        PX.append(xpos[i]+pad_dx[d]); PY.append(ypos[i]+pad_dy[d])
    PX=np.concatenate(PX); PY=np.concatenate(PY)
    AX=np.concatenate([PX,FX]); AY=np.concatenate([PY,FY])
    dx=AX[EI]-AX[EJ]; dy=AY[EI]-AY[EJ]
    d2=dx*dx+dy*dy
    viol_same=int(np.sum(d2<(Rsum_elig+CLEAR)**2))
    if detail:
        k=int(np.argmin(d2)); min_same=float(np.sqrt(max(d2[k],0))-Rsum_elig[k])
    else: min_same=0.0
    viol_bound=int(np.sum(PX-AR_u<X0+EDGE)+np.sum(PX+AR_u>X1-EDGE)+
                   np.sum(PY-AR_u<Y0+EDGE)+np.sum(PY+AR_u>Y1-EDGE))
    viol_body=0
    for i in range(N):
        ax1=xpos[i]-WS[i]/2; ax2=xpos[i]+WS[i]/2; ay1=ypos[i]-HL[i]; ay2=ypos[i]+HL[i]
        for j in range(i+1,N):
            bx1=xpos[j]-WS[j]/2; bx2=xpos[j]+WS[j]/2; by1=ypos[j]-HL[j]; by2=ypos[j]+HL[j]
            ox=min(ax2,bx2)-max(ax1,bx1); oy=min(ay2,by2)-max(ay1,by1)
            if ox>0 and oy>0 and ox*oy>4: viol_body+=1
    td=PX[:,None]-SX[None,:]; tdy=PY[:,None]-SY[None,:]
    t2=td*td+tdy*tdy
    # 真实重叠: 距离<半径和 (且网络不同的elig)
    viol_th=int(np.sum((t2<Rth*Rth)&TH_ELIG))
    if detail:
        t2m=np.where(TH_ELIG,t2,1e18); k=int(np.argmin(t2m))
        ii,jj=np.unravel_index(k,t2m.shape); min_th=float(np.sqrt(t2[ii,jj])-Rth[ii,jj])
    else: min_th=0.0
    hard=viol_same*400+viol_bound*400+viol_body*400+viol_th*2000
    gmin=min(gaps)
    gs=0.0
    for gg in gaps:
        if gg>=9: gs+=60
        elif gg>=8: gs+=50
        elif gg>=6: gs+=25
        elif gg>=4: gs+=5
        else: gs-=100*(4-gg)
    # 排针对齐
    align=-(0.02*sum(abs(ypos[didx[d]]-ideal[d]) for d in des_list if ideal[d] is not None))
    # 强连接靠近
    for ci,seq in enumerate(cols):
        for i in seq:
            for j in seq:
                if i<j and SHARE[i,j]:
                    align-=0.01*SHARE[i,j]*abs(ypos[i]-ypos[j])*0.02
    # 连接多的靠左(按列索引)
    for ci,seq in enumerate(cols):
        for i in seq: align+=0.08*jn[des_list[i]]*(NCOL-1-ci)
    thscore=-(THSMD_MIN-min_th)*3 if min_th<THSMD_MIN else 0
    obj=-hard+gs+align+thscore
    if detail:
        return obj, dict(viol_same=viol_same,viol_bound=viol_bound,viol_body=viol_body,
                         viol_th=viol_th,min_th=round(min_th,2),min_same=round(min_same,2),
                         gaps=[round(x,2) for x in gaps],hard=hard)
    return obj

def random_state():
    perm=list(range(N)); random.shuffle(perm)
    cols=[];p=0
    for s in SIZES:
        seq=sorted(perm[p:p+s],key=lambda i:-(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
        cols.append(seq);p+=s
    return cols

def mutate(cols):
    cols=[list(c) for c in cols]
    r=random.random()
    if r<0.55:
        a,bb=random.sample(range(NCOL),2)
        ia=random.randrange(len(cols[a]));ib=random.randrange(len(cols[bb]))
        cols[a][ia],cols[bb][ib]=cols[bb][ib],cols[a][ia]
        for c in (a,bb):
            cols[c].sort(key=lambda i:-(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
    elif r<0.8:
        a=random.randrange(NCOL);i,j=random.sample(range(len(cols[a])),2)
        cols[a][i],cols[a][j]=cols[a][j],cols[a][i]
    else:
        a=random.randrange(NCOL);cols[a].reverse()
    return cols

def anneal(iters,colx,seed):
    random.seed(seed)
    st=random_state();cur=evaluate(st,colx)
    best=cur;bestst=[list(c) for c in st]
    T0,T1=400.0,0.1
    for it in range(iters):
        T=T0*(T1/T0)**(it/iters)
        ns=mutate(st);ne=evaluate(ns,colx)
        if ne>=cur or random.random()<math.exp((ne-cur)/T):
            st=ns;cur=ne
            if cur>best:best=cur;bestst=[list(c) for c in st]
    return best,bestst

def main():
    best_obj=-1e18;best_cols=None;best_cx=None
    for dx in [BASE_DX-2,BASE_DX,BASE_DX+2]:
        cx=colx_list(dx)
        for run in range(5):
            s,st=anneal(25000,cx,seed=run*97+int(dx*10))
            o,info=evaluate(st,cx,detail=True)
            print(f'dx={dx:.2f} run{run} obj={s:.1f} hard={info["hard"]:.0f} '
                  f'V={info["viol_same"]},{info["viol_bound"]},{info["viol_body"]},{info["viol_th"]} '
                  f'minTH={info["min_th"]:.1f} gaps={info["gaps"]}',flush=True)
            if s>best_obj:best_obj=s;best_cols=st;best_cx=cx
    o,info=evaluate(best_cols,best_cx,detail=True)
    print('\nBEST obj',round(best_obj,1),info)
    ypos,xpos,gaps=build(best_cols,best_cx)
    layout={}
    for ci,seq0 in enumerate(best_cols):
        for k in seq0:
            d=des_list[k]
            layout[d]={'x':round(float(xpos[k]),2),'y':round(float(ypos[k]),2),'rot':90,'layer':1}
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'obj':best_obj,'info':info,'cols':[[des_list[i] for i in c] for c in best_cols],
               'colx':best_cx},open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)

if __name__=='__main__':main()
