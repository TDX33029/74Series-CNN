#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix4: 仅对2对重叠涉及的4片做高覆盖搜索(其余27片固定), 求硬违规0。纯离线。"""
import json,math,random,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)
d=json.load(open(ROOT+'/scratch_b063_redo2/refine2_debug.json',encoding='utf-8'))
pos0={k:tuple(v) for k,v in d['pos'].items()}
FREE=['U8100','U8113','U8122','U8123']

def sc2(p):
    s,st=evaluate(p);return s+10000*st['body'],st

def ann(seed,iters):
    rnd=random.Random(seed);cur=dict(pos0);cs,ct=sc2(cur)
    best=dict(cur);bs,bt=cs,ct;t0=time.time()
    # 候选板面位置池
    pool=[]
    for rot in (90,0):
        for x in range(260,3161,45):
            for y in range(-3040,-169,45):
                pool.append((float(x),float(y),rot))
    for it in range(iters):
        T=max(0.5,8000.0*(1-it/iters)**1.5)
        if rnd.random()<0.25:
            a,b=rnd.sample(FREE,2);trial=dict(cur);trial[a],trial[b]=cur[b],cur[a]
        else:
            k=rnd.choice(FREE)
            if rnd.random()<0.55:
                cand=rnd.choice(pool)
            else:
                x,y,rot=cur[k];t=rnd.random()
                if t<0.4:y+=rnd.gauss(0,30)
                elif t<0.7:x+=rnd.gauss(0,30)
                else:rot=0 if rot==90 else 90
                cand=(round(x,1),round(y,1),rot)
            x,y,rot=cand
            u=U[k];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
            if x-w/2<205 or x+w/2>3360 or y-h/2>=-12 or y+h/2<=-3215:continue
            trial=dict(cur);trial[k]=cand
        ts,tt=sc2(trial);delta=ts-cs
        if delta<=0 or rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%15000==0:
            print(f's{seed} it{it} T{T:.0f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    return bs,bt,best

overall=None
for seed in [101,202,303,404]:
    bs,bt,bp=ann(seed,90000)
    print('SEED',seed,'FINAL',bt,flush=True)
    if overall is None or bs<overall[0]:overall=(bs,bt,bp)
    if bt['hard']==0 and bt['thsmd_min']>=25:break
bs,bt,bp=overall
print('OVERALL',bt,'free',{k:bp[k] for k in FREE})
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':bs,'st':bt,'pos':{k:list(bp[k]) for k in sorted(bp)}},
          open(ROOT+'/scratch_b063_redo2/fix4_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
