#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fixpair: 每次只重定位一对重叠中的2片(其余固定), 随机采样候选组合。纯离线。"""
import json,random,math
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)
d=json.load(open(ROOT+'/scratch_b063_redo2/refine2_debug.json',encoding='utf-8'))
base={k:tuple(v) for k,v in d['pos'].items()}
PAIRS=[('U8100','U8113'),('U8122','U8123')]

def cands_for(k):
    u=U[k];good=[]
    for rot in (90,0):
        rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        for x in range(260,3201,40):
            for y in range(-3040,-189,40):
                if x-w/2<205 or x+w/2>3370 or y-h/2>=-12 or y+h/2<=-3215:continue
                good.append((float(x),float(y),rot))
    return good

rnd=random.Random(9)
for pair in PAIRS:
    a,b=pair
    cands={k:cands_for(k) for k in pair}
    best=None
    for it in range(300000):
        trial=dict(base)
        for k in pair:
            x,y,rot=rnd.choice(cands[k])
            trial[k]=(x,y,rot)
        sc,st=evaluate(trial)
        if best is None or sc<best[0]:
            best=(sc,st,dict(trial))
        if st['hard']==0 and st['thsmd_min']>=25:break
    sc,st,bp=best
    print('PAIR',pair,'best',st,{k:bp[k] for k in pair},flush=True)
    # 若改善则更新base
    if sum(st.values())<2 or st['hard']<2:
        base=bp

lay={k:{'x':base[k][0],'y':base[k][1],'rot':base[k][2],'layer':1} for k in sorted(base)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('final',evaluate(base)[1])
print('wrote',OUT)
