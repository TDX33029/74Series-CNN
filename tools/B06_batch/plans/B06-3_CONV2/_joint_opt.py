#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""联合优化: 固定9列 x=[347..3227] 间距360(异层避让), SA优化芯片->列分配+每列y偏移,
目标: 跨列真实焊盘间隙>=6 + 列内本体间隙>=8 + 排针对齐 + 强连接相邻。numpy向量化。
"""
import json, random, math, re, numpy as np

ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
MEAS=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_measure.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_joint_report.json'
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}

b=json.load(open(BOARD,encoding='utf-8'))
meas=json.load(open(MEAS,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
des_list=sorted(meas.keys()); N=len(des_list); idx={d:i for i,d in enumerate(des_list)}
SIZES=[3,4,3,4,3,4,3,4,3]
X0,DX=347.0,360.0
COLX=[X0+i*DX for i in range(9)]
AVAIL=3228.3465-2*11.8

half=np.array([meas[d]['half'] for d in des_list])
pup =np.array([meas[d]['pup'] for d in des_list])
pdn =np.array([meas[d]['pdn'] for d in des_list])
ideal=[meas[d]['ideal'] for d in des_list]
jn  =np.array([meas[d]['jn'] for d in des_list])
L   =np.array([meas[d]['L'] for d in des_list])
# 焊盘相对偏移(x集合, y集合, r, net集合)
pinfo=[]
for d in des_list:
    c=comps[d]; xs=[p['x']-c['x'] for p in c['pins']]; ys=[p['y']-c['y'] for p in c['pins']]
    rs=[max(p['pad'][1],p['pad'][2])/2 for p in c['pins']]
    nets=[(p.get('net') or '').upper() for p in c['pins']]
    pinfo.append((np.array(xs),np.array(ys),np.array(rs),nets))
# 共享网络
uset={d:set(p['net'] for p in comps[d]['pins'] if p['net'] and p['net'].upper() not in SKIP) for d in des_list}
SHARE=np.zeros((N,N))
for i in range(N):
    for j in range(i+1,N):
        s=len(uset[des_list[i]]&uset[des_list[j]]);SHARE[i][j]=SHARE[j][i]=s

# 每列的"模板": 给定分配seq和列内gap, 计算各芯片中心y(相对列顶)
def col_positions(seq):
    """seq: list of chip idx (上到下). 返回(中心y列表, gap) 本体间隙取8"""
    n=len(seq); GAP=8.0
    h=[half[i] for i in seq]
    base=h[0]+h[-1]+2*sum(h[1:-1])
    gap=max(8.0,(AVAIL-base)/n)  # 均分余量, >=8
    ys=[0.0]
    for k in range(1,n):
        ys.append(ys[-1]-(h[k-1]+h[k]+gap))
    return np.array(ys),gap

def eval_cols(cols, shifts):
    """返回 min跨列gap, 越界惩罚, pin偏差, 连接惩罚"""
    # 各列各芯片中心绝对y
    pos={}; gaps={}
    for ci,seq in enumerate(cols):
        ys,g=col_positions(seq);gaps[ci]=g
        for k,i in enumerate(seq):
            pos[i]=ys[k]+shifts[ci]
    # 跨列焊盘间隙(相邻列)
    min_g=1e9; nviol=0
    for ci in range(8):
        c1,c2=cols[ci],cols[ci+1]
        x1,x2=COLX[ci],COLX[ci+1]
        for i in c1:
            px1,py1,r1,n1=pinfo[i];py1=py1+pos[i]
            for j in c2:
                px2,py2,r2,n2=pinfo[j];py2=py2+pos[j]
                dx=px1[:,None]-px2[None,:]+x1-x2
                dy=py1[:,None]-py2[None,:]
                g=np.hypot(dx,dy)-r1[:,None]-r2[None,:]
                # 同net跳过
                for a in range(len(n1)):
                    for bb in range(len(n2)):
                        if n1[a] and n2[bb] and n1[a]==n2[bb]:g[a,bb]=1e6
                mg=g.min()
                if mg<min_g:min_g=mg
                nviol+=int(np.sum(g<6))
    # 越界
    ob=0
    for i,y in pos.items():
        px,py,r,net=pinfo[i]
        if np.max(py+y+r)>-11.8+2 or np.min(py+y-r)<-3216.55-2: ob+=1
    # pin偏差
    pin=0.0
    for i,y in pos.items():
        if ideal[i] is not None:pin+=abs(y-ideal[i])
    # 连接
    conn=0.0
    for i in range(N):
        for j in range(i+1,N):
            if SHARE[i][j]:
                ci=next(c for c,s in enumerate(cols) if i in s)
                cj=next(c for c,s in enumerate(cols) if j in s)
                conn+=SHARE[i][j]*(abs(ci-cj)*30+abs(pos[i]-pos[j])*0.02)
    return min_g,nviol,ob,pin,conn,gaps

def score(cols,shifts):
    mg,nv,ob,pin,conn,gaps=eval_cols(cols,shifts)
    s=0.0
    s+=min(mg,20)*50          # 跨列间隙奖励
    s-=nv*30                  # 跨列违规
    s-=ob*500                 # 越界
    s-=pin*0.008              # 排针对齐
    s-=conn*0.03              # 连接
    for ci in range(9):
        g=gaps[ci]
        s+=min(g,12)*8         # 列内间隙奖励
    return s

def rand_state():
    perm=list(range(N));random.shuffle(perm)
    cols=[];p=0
    for s in SIZES:
        seq=sorted(perm[p:p+s],key=lambda i:-(ideal[i] if ideal[i] is not None else -99999))
        cols.append(seq);p+=s
    shifts=np.array([0.0]*9)
    return cols,shifts

def mutate(cols,shifts):
    cols=[list(c) for c in cols];shifts=shifts.copy()
    r=random.random()
    if r<0.5:
        a,b=random.sample(range(9),2)
        ia=random.randrange(len(cols[a]));ib=random.randrange(len(cols[b]))
        cols[a][ia],cols[b][ib]=cols[b][ib],cols[a][ia]
        for c in (a,b):cols[c].sort(key=lambda i:-(ideal[i] if ideal[i] is not None else -99999))
    elif r<0.7:
        a=random.randrange(9);i,j=random.sample(range(len(cols[a])),2)
        cols[a][i],cols[a][j]=cols[a][j],cols[a][i]
    else:
        a=random.randrange(9);shifts[a]+=random.uniform(-30,30)
    return cols,shifts

def main():
    random.seed(20261121)
    cols,shifts=rand_state();cur=score(cols,shifts)
    best=cur;bcols=[list(c) for c in cols];bsh=shifts.copy()
    T0=500.0;T1=0.1;IT=1500
    for it in range(IT):
        T=T0*(T1/T0)**(it/IT)
        nc,ns=mutate(cols,shifts);ne=score(nc,ns)
        if ne>=cur or random.random()<math.exp((ne-cur)/T):
            cols,shifts,cur=nc,ns,ne
            if cur>best:
                best=cur;bcols=[list(c) for c in cols];bsh=shifts.copy()
    mg,nv,ob,pin,conn,gaps=eval_cols(bcols,bsh)
    print(f'best score={best:.1f} min跨列gap={mg:.2f} 违规={nv} 越界={ob} pin={pin:.0f} conn={conn:.0f}')
    print('gaps:',{c:round(gaps[c],1) for c in gaps})
    print('shifts:',{c:round(bsh[c],1) for c in range(9)})
    # 输出layout
    layout={}
    for ci,seq in enumerate(bcols):
        ys,g=col_positions(seq)
        for k,i in enumerate(seq):
            layout[des_list[i]]={'x':round(COLX[ci],2),'y':round(ys[k]+bsh[ci],2),'rot':90,'layer':1}
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'score':best,'cols':[[des_list[i] for i in c] for c in bcols],
               'shifts':list(map(float,bsh)),'colx':COLX,'min_gap':float(mg),'nviol':nv,'ob':ob},
              open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)

if __name__=='__main__':main()
