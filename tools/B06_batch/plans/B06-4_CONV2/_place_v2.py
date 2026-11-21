#!/usr/bin/env python3
"""构造新布局：沿用原7列安全x，列内用place()精确放置；col2085/col2512各减1片，
把这2片作为自由件用退火找空位。输出候选layout供真工具验证。"""
import json,re,math,random,collections,sys
sys.path.insert(0,'tools/B06_batch/plans/B06-4_CONV2')
import _fix_v2 as F

COLS=[450.0,865.0,1265.0,1667.7,2085.2,2512.7,3078.0]
YTOP=-13.0;YBOT=-3228.3465+11.8+2.0;G=10.0
ORIG={
 0:['U15012','U8138','U8137','U8139'],
 1:['U8134','U8135','U8136'],
 2:['U8007','U8009','U8011','U8141'],
 3:['U8008','U8142','U8010'],
 4:['U8016','U8019','U8017','U8018'],
 5:['U8143','U8155','U8020','U8148'],
 6:['U8132','U8133'],
}
# 移除: col4 去 U8019, col5 去 U8020
FREE=['U8019','U8020']
ORIG[4]=['U8016','U8017','U8018']
ORIG[5]=['U8148','U8143','U8155']

def place(order,g=G,hconstraint=False):
    n=len(order);ys=[]
    for k,d in enumerate(order):
        ep=F.U[d]['Ep90'];ideal=F.IDEAL[d] if F.IDEAL[d] is not None else -1600.0
        y=min(max(ideal,YBOT+ep),YTOP-ep)
        if k>0:
            sep=max((F.U[order[k-1]]['L']+F.U[d]['L'])/2+g, F.U[order[k-1]]['Ep90']+ep+7.0)
            y=min(y,ys[-1]-sep)
        ys.append(y)
    delta=max(0.0,(YBOT+F.U[order[-1]]['Ep90'])-ys[-1])
    ys=[y+delta for y in ys]
    # 水平件U8140在(1900,-2980)，覆盖 col3/col4：底片下沿须高于H上沿
    if hconstraint:
        need=-2990.0+196.8+8.0+F.U[order[-1]]['Ep90']
        if ys[-1]<need:
            sh=need-ys[-1];ys=[y+sh for y in ys]
    if ys[0]>YTOP-F.U[order[0]]['Ep90']+1e-6:
        raise ValueError('col infeasible top '+str(order))
    return ys

def build(hx,hy,free_rot):
    pos={}
    for ci in range(7):
        order=sorted(ORIG[ci],key=lambda d:(F.IDEAL[d] if F.IDEAL[d] is not None else -1600.0),reverse=True)
        ys=place(order,hconstraint=(ci in (3,4)))
        for d,y in zip(order,ys):pos[d]=(COLS[ci],round(y,1),90)
    for i,d in enumerate(FREE):
        if i<len(hx) and i<len(hy) and i<len(free_rot):pos[d]=(hx[i],hy[i],free_rot[i])
    pos['U8140']=(1900.0,-2990.0,0)  # 水平件保持原位
    return pos

if __name__=='__main__':
    # 先检查基础列(不含FREE、含水平件)
    pos=build([], [], [])
    for d in FREE:pos.pop(d,None)
    s,st=F.evaluate(pos)
    print('base(cols only):',st,'score',round(s))
    for ci in range(7):
        order=sorted(ORIG[ci],key=lambda d:(F.IDEAL[d] if F.IDEAL[d] is not None else -1600.0),reverse=True)
        print(ci,'x',COLS[ci],[(d,pos[d][1]) for d in order])
    # 退火放置2片自由件
    rnd=random.Random(777)
    def rndpos():
        return (rnd.uniform(400,3300),rnd.uniform(-3100,-200),rnd.choice([0,90]))
    cur=dict(pos)
    for d in FREE:cur[d]=rndpos()
    cs,ct=F.evaluate(cur)
    best=dict(cur);bs,bt=cs,ct
    IT=30000
    for it in range(IT):
        T=max(0.2,30.0*(1-it/IT))
        d=rnd.choice(FREE);trial=dict(cur)
        if rnd.random()<0.15:
            trial[d]=rndpos()
        else:
            x,y,rot=trial[d]
            if rnd.random()<0.5:x+=rnd.gauss(0,25)
            else:y+=rnd.gauss(0,25)
            if rnd.random()<0.05:rot=0 if rot==90 else 90
            trial[d]=(round(x,1),round(y,1),rot)
        ts,tt=F.evaluate(trial)
        if ts<cs or rnd.random()<math.exp(-(ts-cs)/T):
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%5000==0:print(f'it{it} cur={cs:.0f} best={bs:.0f} {bt}',flush=True)
    print('FINAL',bt,'score',round(bs))
    for d in FREE:print(' free',d,best[d])
    lay={d:{'x':best[d][0],'y':best[d][1],'rot':best[d][2],'layer':1} for d in sorted(best)}
    json.dump(lay,open('tools/B06_batch/plans/B06-4_CONV2/_v2_candidate.json','w'),indent=1)
    print('wrote _v2_candidate.json')
