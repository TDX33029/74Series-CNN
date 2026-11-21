#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""solve7: 随机初值(含rot0) + 长时高温退火, 搜索全新布局解。纯离线。"""
import json,random,math,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)

def init(seed):
    rnd=random.Random(seed);p={}
    # 8行4列网格, 随机rot
    for i,d in enumerate(UD):
        row=i//4;col=i%4
        x=620+col*780+rnd.uniform(-40,40)
        y=-350-row*400+rnd.uniform(-30,30)
        rot=rnd.choice([0,0,90,90])
        u=U[d];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        x=min(max(x,205+w/2),3360-w/2)
        y=min(max(y,-3215+h/2),-12-h/2)
        p[d]=(round(x,1),round(y,1),rot)
    return p

def sc2(p):
    s,st=evaluate(p);return s+10000*st['body'],st

def ann(seed,iters):
    rnd=random.Random(seed+9000)
    cur=init(seed);cs,ct=sc2(cur);best=dict(cur);bs,bt=cs,ct;t0=time.time()
    print('init',seed,ct,flush=True)
    for it in range(iters):
        T=max(0.3,15000.0*(1-it/iters)**1.8)
        mv=rnd.random();trial=dict(cur)
        if mv<0.18:
            a,b=rnd.sample(UD,2);trial[a],trial[b]=cur[b],cur[a]
        else:
            k=rnd.choice(UD);x,y,rot=cur[k];t=rnd.random()
            if t<0.25:y+=rnd.gauss(0,30)
            elif t<0.45:x+=rnd.gauss(0,30)
            elif t<0.58:rot=0 if rot==90 else 90
            elif t<0.72:y+=rnd.gauss(0,100)
            elif t<0.86:x+=rnd.gauss(0,140)
            else:
                x=rnd.uniform(230,3200);y=rnd.uniform(-3050,-180)
                if rnd.random()<0.5:rot=0 if rot==90 else 90
            u=U[k];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
            if x-w/2<205 or x+w/2>3380 or y-h/2>=-12 or y+h/2<=-3215:continue
            trial[k]=(round(x,1),round(y,1),rot)
        ts,tt=sc2(trial);delta=ts-cs
        if delta<=0 or rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%15000==0:
            print(f's{seed} it{it} T{T:.0f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    return bs,bt,best

overall=None
for seed in [1,2,3]:
    bs,bt,bp=ann(seed,120000)
    print('SEED',seed,'FINAL',bt,flush=True)
    if overall is None or bs<overall[0]:overall=(bs,bt,bp)
    if bt['hard']==0 and bt['thsmd_min']>=25:break
bs,bt,bp=overall
print('OVERALL',bt)
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':bs,'st':bt,'pos':{k:list(bp[k]) for k in sorted(bp)}},
          open(ROOT+'/scratch_b063_redo2/solve7_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
