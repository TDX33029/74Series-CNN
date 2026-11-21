#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""refine3: hard=2解出发, 高温退火跨越势垒(允许暂时1-2硬违规), 含交换/整列平移。纯离线。"""
import json,math,random,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)
d=json.load(open(ROOT+'/scratch_b063_redo2/refine2_debug.json',encoding='utf-8'))
pos0={k:tuple(v) for k,v in d['pos'].items()}

def sc2(p):
    s,st=evaluate(p);return s+10000*st['body'],st

def ann(seed,iters,start):
    rnd=random.Random(seed);cur=dict(start);cs,ct=sc2(cur)
    best=dict(cur);bs,bt=cs,ct;t0=time.time()
    for it in range(iters):
        T=max(1.0,12000.0*(1.0-it/iters)**2)
        mv=rnd.random();trial=dict(cur)
        if mv<0.25:
            a,b=rnd.sample(UD,2);trial[a],trial[b]=cur[b],cur[a]
        elif mv<0.32:
            # 同一x列整体平移(选一个x附近的所有芯片一起左右移)
            x0=rnd.choice([cur[k][0] for k in UD])
            dx=rnd.choice([-40,40,-80,80])
            for k in UD:
                if abs(cur[k][0]-x0)<90:
                    xx=cur[k][0]+dx
                    u=U[k];rr=abs(cur[k][2])%180;w=(u['W'] if rr==90 else u['L'])
                    if xx-w/2<205 or xx+w/2>3390:continue
                    trial[k]=(round(xx,1),cur[k][1],cur[k][2])
        else:
            k=rnd.choice(UD);x,y,rot=cur[k];t=rnd.random()
            if t<0.25:y+=rnd.gauss(0,25)
            elif t<0.45:x+=rnd.gauss(0,25)
            elif t<0.55:rot=0 if rot==90 else 90
            elif t<0.7:y+=rnd.gauss(0,90)
            elif t<0.85:x+=rnd.gauss(0,140)
            else:
                x=rnd.uniform(230,3150);y=rnd.uniform(-3050,-180)
                if rnd.random()<0.5:rot=0 if rot==90 else 90
            u=U[k];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
            if x-w/2<205 or x+w/2>3390 or y-h/2>=-12 or y+h/2<=-3215:continue
            trial[k]=(round(x,1),round(y,1),rot)
        ts,tt=sc2(trial);delta=ts-cs
        if delta<=0 or rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%10000==0:
            print(f's{seed} it{it} T{T:.0f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    return bs,bt,best

overall=None
for seed in [7,8,9]:
    bs,bt,bp=ann(seed,60000,pos0)
    print('SEED',seed,'FINAL',bt,flush=True)
    if overall is None or bs<overall[0]:overall=(bs,bt,bp)
    if bt['hard']==0 and bt['thsmd_min']>=25:break
bs,bt,bp=overall
print('OVERALL',bt)
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':bs,'st':bt,'pos':{k:list(bp[k]) for k in sorted(bp)}},
          open(ROOT+'/scratch_b063_redo2/refine3_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
