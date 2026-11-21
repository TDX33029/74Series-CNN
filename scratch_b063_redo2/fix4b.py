#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix4b: 对4片重叠芯片, 先筛出与其余27片零冲突的候选位, 再组合搜索全体零违规。纯离线。"""
import json,itertools,random,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)
d=json.load(open(ROOT+'/scratch_b063_redo2/refine2_debug.json',encoding='utf-8'))
base={k:tuple(v) for k,v in d['pos'].items()}
FREE=['U8100','U8113','U8122','U8123']
OTHER=[k for k in UD if k not in FREE]

def evaluate_sel(pos, keys):
    """只评估给定keys的芯片 + 所有固定对象/FIX之间的违规, 忽略其它U"""
    pads=[];bodies=[]
    for k in keys:
        x,y,rot=pos[k];pads+=chip_pads(k,x,y,rot);bodies.append(chip_body(k,x,y,rot))
    allpads=pads+FIX
    v=0
    # 同层: 选中U之间 + 选中U与FIX
    for i,a in enumerate(pads):
        for j,b in enumerate(allpads):
            if b[4].startswith('U') and a[4]>=b[4]:continue
            if a[4]==b[4]:continue
            if a[5]!=b[5]:continue
            if a[3] and b[3] and a[3]==b[3]:continue
            if (a[0]-b[0])**2+(a[1]-b[1])**2 < (a[2]+b[2]+CLEAR)**2:v+=1
    ob=0
    for x,y,r,net,des,lay in pads:
        if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE:ob+=1
    bo=0
    for i in range(len(bodies)):
        for j in range(i+1,len(bodies)):
            a,b=bodies[i],bodies[j]
            ox=min(a[2],b[2])-max(a[0],b[0]);oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4:bo+=1
    vt=0
    for p in pads:
        cx,cy=int(p[0]//CELL),int(p[1]//CELL)
        for sb in SMDNEAR.get((cx,cy),()):
            if p[3] and sb[3] and p[3]==sb[3]:continue
            if math.hypot(p[0]-sb[0],p[1]-sb[1])-p[2]-sb[2]<0:vt+=1
    return v+ob+bo+vt

print('base relevant',evaluate_sel(base,FREE))
cands={}
for k in FREE:
    good=[];u=U[k]
    for rot in (90,0):
        rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        for x in range(260,3201,50):
            for y in range(-3020,-189,50):
                if x-w/2<205 or x+w/2>3370 or y-h/2>=-12 or y+h/2<=-3215:continue
                t=dict(base);t[k]=(float(x),float(y),rot)
                if evaluate_sel(t,[k])==0:
                    # TH-SMD min check
                    good.append((float(x),float(y),rot))
    cands[k]=good
    print(k,'candidates',len(good),flush=True)

# 组合搜索: 随机采样4元组, 用完整evaluate验证
rnd=random.Random(5);best=None
for it in range(200000):
    trial=dict(base)
    for k in FREE:
        if cands[k]:trial[k]=rnd.choice(cands[k])
    sc,st=evaluate(trial)
    if best is None or sc<best[0]:
        best=(sc,st,dict(trial));print('it',it,'best',round(sc),st,flush=True)
    if st['hard']==0 and st['thsmd_min']>=25:break
sc,st,bp=best
print('FINAL',st,{k:bp[k] for k in FREE})
lay={k:{'x':bp[k][0],'y':bp[k][1],'rot':bp[k][2],'layer':1} for k in sorted(bp)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'score':sc,'st':st,'pos':{k:list(bp[k]) for k in sorted(bp)}},
          open(ROOT+'/scratch_b063_redo2/fix4b_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
