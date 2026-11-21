#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 solve6 最优解出发, 集中修复剩余本体重叠, 保持同层/越界/TH-SMD=0。纯离线。"""
import json,math,random,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)

d=json.load(open(ROOT+'/scratch_b063_redo2/solve6_debug.json',encoding='utf-8'))
pos={k:tuple(v) for k,v in d['pos'].items()}
print('start',evaluate(pos)[1])

def overlaps(p):
    bodies={}
    for k in p:
        x,y,rot=p[k];bodies[k]=chip_body(k,x,y,rot)
    out=[]
    for i,a in enumerate(UD):
        for b in UD[i+1:]:
            A=bodies[a];B=bodies[b]
            ox=min(A[2],B[2])-max(A[0],B[0]);oy=min(A[3],B[3])-max(A[1],B[1])
            if ox>0 and oy>0 and ox*oy>4:out.append((a,b,ox,oy))
    return out

def anneal2(seed,iters):
    rnd=random.Random(seed)
    cur=dict(pos);cs,ct=evaluate(cur);best=dict(cur);bs,bt=cs,ct
    t0=time.time()
    for it in range(iters):
        T=max(0.05,12.0*(1.0-it/iters))
        ov=overlaps(cur)
        # 60% 概率挑一个正在重叠的芯片
        if ov and rnd.random()<0.75:
            a,b,ox,oy=rnd.choice(ov)
            dsel=a if rnd.random()<0.5 else b
        else:
            dsel=rnd.choice(UD)
        x,y,rot=cur[dsel];mv=rnd.random()
        if mv<0.20:y+=rnd.gauss(0,30)
        elif mv<0.40:x+=rnd.gauss(0,30)
        elif mv<0.50:rot=0 if rot==90 else 90
        elif mv<0.65:y+=rnd.gauss(0,90)
        elif mv<0.80:x+=rnd.gauss(0,150)
        else:  # 大范围重定位重叠片到板面空处
            x=rnd.uniform(230,3000);y=rnd.uniform(-3050,-150)
            if rnd.random()<0.4:rot=0 if rot==90 else 90
        u=U[dsel];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        if x-w/2<205 or x+w/2>3400 or y-h/2>=-12 or y+h/2<=-3215:continue
        trial=dict(cur);trial[dsel]=(round(x,1),round(y,1),rot)
        ts,tt=evaluate(trial)
        delta=ts-cs
        if delta<=0 or rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%5000==0:
            print(f'seed{seed} it{it} T{T:.2f} best={bs:.0f} {bt} ov={len(ov)} t={time.time()-t0:.0f}s',flush=True)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    return bs,bt,best

overall=None
for seed in [1,2,3,4,5,6]:
    bs,bt,bp=anneal2(seed,40000)
    print('SEED',seed,'FINAL',bt,flush=True)
    if overall is None or bs<overall[0]:overall=(bs,bt,bp)
    if bt['hard']==0 and bt['thsmd_min']>=25:break
bs,bt,bp=overall
print('OVERALL',bt,'score',round(bs))
print('overlaps',overlaps(bp))
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':bs,'st':bt,'pos':{k:list(bp[k]) for k in sorted(bp)},'overlaps':overlaps(bp)},
          open(ROOT+'/scratch_b063_redo2/refine_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
