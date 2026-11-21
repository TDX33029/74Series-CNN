#!/usr/bin/env python3
"""全芯片退火：从干净列布局出发，为2片被挤出的芯片寻找合法空位。"""
import sys,json,random,math,time
sys.path.insert(0,'tools/B06_batch/plans/B06-4_CONV2')
import _fix_v2 as F,_place_v2 as P

def score(pos):
    s,st=F.evaluate(pos)
    return s,st

def run(seed,iters):
    rnd=random.Random(seed)
    pos=P.build([],[],[])
    for d in P.FREE:pos.pop(d,None)
    # 两片自由件初始放在顶部空带附近
    pos['U8019']=(2400.0,-260.0,0)
    pos['U8020']=(3450.0,-310.0,0)
    cur=dict(pos);cs,ct=score(cur)
    best=dict(cur);bs,bt=cs,ct
    t0=time.time()
    for it in range(iters):
        T=max(0.15,25.0*(1-it/iters))
        d=rnd.choice(list(cur))
        x,y,rot=cur[d]
        mv=rnd.random()
        if mv<0.35:x+=rnd.gauss(0,14)
        elif mv<0.70:y+=rnd.gauss(0,14)
        elif mv<0.80:rot=0 if rot==90 else 90
        elif mv<0.90:x+=rnd.gauss(0,55)
        else:y+=rnd.gauss(0,55)
        u=F.U[d];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        if x-w/2<190 or x+w/2>3350 or y+h/2>-15 or y-h/2<-3210:continue
        trial=dict(cur);trial[d]=(round(x,1),round(y,1),rot)
        ts,tt=score(trial)
        if ts<cs or rnd.random()<math.exp(-(ts-cs)/T):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%20000==0:
            print(f'seed{seed} it{it} T{T:.1f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
    return bs,bt,best

if __name__=='__main__':
    overall=None
    for seed in [101,202,303]:
        bs,bt,best=run(seed,70000)
        print('SEED',seed,'FINAL',bt,flush=True)
        if overall is None or bs<overall[0]:overall=(bs,bt,best)
    bs,bt,best=overall
    print('OVERALL',bt)
    lay={d:{'x':best[d][0],'y':best[d][1],'rot':best[d][2],'layer':1} for d in sorted(best)}
    json.dump(lay,open('tools/B06_batch/plans/B06-4_CONV2/_v2_candidate.json','w'),indent=1)
    print('wrote candidate')
