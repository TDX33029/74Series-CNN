#!/usr/bin/env python3
"""最终结构化布局：顶部空带放水平件U8140，7列容纳其余24片（PDIP28下移让出顶带）。"""
import sys,json,math
sys.path.insert(0,'tools/B06_batch/plans/B06-4_CONV2')
import _fix_v2 as F

COLS=[450.0,865.0,1265.0,1667.7,2085.2,2512.7,3078.0]
ASSIGN={
 0:['U15012','U8138','U8137','U8139'],
 1:['U8134','U8135','U8136'],
 2:['U8007','U8009','U8011','U8141'],
 3:['U8008','U8010','U8148'],
 4:['U8016','U8017','U8018','U8019'],
 5:['U8020','U8142','U8143','U8155'],
 6:['U8132','U8133'],
}
YT=-13.0;YB=-3228.3465+11.8+2.0;G=9.0

def place(order):
    ys=[]
    for k,d in enumerate(order):
        ep=F.U[d]['Ep90']
        if k==0:
            y=F.IDEAL[d] if F.IDEAL[d] is not None else -450.0
            y=min(y,YT-ep);y=max(y,YB+ep)
        else:
            sep=max((F.U[order[k-1]]['L']+F.U[d]['L'])/2+G,F.U[order[k-1]]['Ep90']+ep+8.0)
            y=ys[-1]-sep
        ys.append(y)
    delta=max(0.0,(YB+F.U[order[-1]]['Ep90'])-ys[-1]);ys=[y+delta for y in ys]
    if ys[0]>YT-F.U[order[0]]['Ep90']+1e-6:raise ValueError('top '+str(order))
    return ys

def build():
    pos={}
    for ci in range(6):
        order=sorted(ASSIGN[ci],key=lambda d:(F.IDEAL[d] if F.IDEAL[d] is not None else -500.0),reverse=True)
        for d,y in zip(order,place(order)):pos[d]=(COLS[ci],round(y,1),90)
    # PDIP28下移让出顶部空带
    for d,y in zip(ASSIGN[6],[-1150.0,-2530.0]):pos[d]=(COLS[6],y,90)
    pos['U8140']=(3450.0,-270.0,0)  # 顶部空带水平件
    return pos

if __name__=='__main__':
    pos=build();print('n',len(pos))
    s,st=F.evaluate(pos);print(st,'score',round(s))
    for d in sorted(pos):print(' ',d,pos[d])
    json.dump({d:{'x':pos[d][0],'y':pos[d][1],'rot':pos[d][2],'layer':1} for d in sorted(pos)},
              open('tools/B06_batch/plans/B06-4_CONV2/_final_candidate.json','w'),indent=1)
