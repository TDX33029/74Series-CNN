#!/usr/bin/env python3
"""结构化布局：顶部空带放4片水平件，PDIP28列下移，其余19片入6列。"""
import sys,json,math
sys.path.insert(0,'tools/B06_batch/plans/B06-4_CONV2')
import _fix_v2 as F,_place_v2 as P

COLS=[450.0,865.0,1265.0,1667.7,2085.2,2512.7]
ASSIGN={
 0:['U15012','U8138','U8137','U8009'],
 1:['U8134','U8135','U8136'],
 2:['U8007','U8011','U8141','U8020'],
 3:['U8008','U8142','U8140'],
 4:['U8019','U8143','U8148'],
 5:['U8155','U8010'],
}
TOP=['U8016','U8017','U8018','U8139']
TOPX=[600.0,1400.0,2200.0,3000.0];TOPY=-275.0

def build():
    pos={}
    for ci in range(6):
        order=sorted(ASSIGN[ci],key=lambda d:(F.IDEAL[d] if F.IDEAL[d] is not None else -1600.0),reverse=True)
        # 自实现放置：无J-net芯片紧贴前片，不用-1600占位
        ys=[];YT=-13.0;YB=-3228.3465+11.8+2.0
        for k,d in enumerate(order):
            ep=F.U[d]['Ep90']
            if k==0:
                y=min(F.IDEAL[d] if F.IDEAL[d] is not None else -500.0,YT-ep)
                y=max(y,YB+ep)
            else:
                sep=max((F.U[order[k-1]]['L']+F.U[d]['L'])/2+8.0,F.U[order[k-1]]['Ep90']+ep+7.0)
                y=ys[-1]-sep
            ys.append(y)
        delta=max(0.0,(YB+F.U[order[-1]]['Ep90'])-ys[-1]);ys=[y+delta for y in ys]
        if ys[0]>YT-F.U[order[0]]['Ep90']:raise ValueError('top '+str(order))
        for d,y in zip(order,ys):pos[d]=(COLS[ci],round(y,1),90)
    for d,x in zip(TOP,TOPX):pos[d]=(x,TOPY,0)
    pos['U8132']=(3078.0,-1150.0,90)
    pos['U8133']=(3078.0,-2530.0,90)
    return pos

if __name__=='__main__':
    pos=build()
    print('n=',len(pos))
    s,st=F.evaluate(pos)
    print(st,'score',round(s))
    for d in sorted(pos):print(' ',d,pos[d])
    json.dump({d:{'x':pos[d][0],'y':pos[d][1],'rot':pos[d][2],'layer':1} for d in sorted(pos)},
              open('tools/B06_batch/plans/B06-4_CONV2/_structured_candidate.json','w'),indent=1)
