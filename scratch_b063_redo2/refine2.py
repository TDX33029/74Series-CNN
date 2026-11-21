#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""refine2: 从hard=3解出发, 加入交换两片位置的移动, 强罚本体重叠。纯离线。"""
import json,math,random,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)

d=json.load(open(ROOT+'/scratch_b063_redo2/refine_debug.json',encoding='utf-8'))
pos0={k:tuple(v) for k,v in d['pos'].items()}

def score2(pos):
    s,st=evaluate(pos)
    # 额外加重本体
    return s + 10000*st['body'], st

def ann(seed,iters,start,T0,T1):
    rnd=random.Random(seed)
    cur=dict(start);cs,ct=score2(cur);best=dict(cur);bs,bt=cs,ct
    t0=time.time()
    for it in range(iters):
        T=max(T1,T0*(1-it/iters))
        mv=rnd.random()
        if mv<0.22:  # 交换两片完整位置(含rot)
            a,b=rnd.sample(UD,2)
            trial=dict(cur);trial[a],trial[b]=cur[b],cur[a]
        else:
            dsel=rnd.choice(UD);x,y,rot=cur[dsel]
            t=rnd.random()
            if t<0.3:y+=rnd.gauss(0,25)
            elif t<0.55:x+=rnd.gauss(0,25)
            elif t<0.65:rot=0 if rot==90 else 90
            elif t<0.8:y+=rnd.gauss(0,80)
            else:x+=rnd.gauss(0,120)
            u=U[dsel];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
            if x-w/2<205 or x+w/2>3390 or y-h/2>=-12 or y+h/2<=-3215:continue
            trial=dict(cur);trial[dsel]=(round(x,1),round(y,1),rot)
        ts,tt=score2(trial)
        delta=ts-cs
        if delta<=0 or rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%8000==0:
            print(f's{seed} it{it} T{T:.2f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    return bs,bt,best

overall=None
for seed in [11,22,33,44,55]:
    bs,bt,bp=ann(seed,70000,pos0,18.0,0.08)
    print('SEED',seed,'FINAL',bt,flush=True)
    if overall is None or bs<overall[0]:overall=(bs,bt,bp)
    if bt['hard']==0 and bt['thsmd_min']>=25:break
bs,bt,bp=overall
print('OVERALL',bt)
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':bs,'st':bt,'pos':{k:list(bp[k]) for k in sorted(bp)}},
          open(ROOT+'/scratch_b063_redo2/refine2_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
