#!/usr/bin/env python3
"""水平货架式打包：所有芯片rot=0，按焊盘宽度顺序装入行。"""
import sys,json,math
sys.path.insert(0,'tools/B06_batch/plans/B06-4_CONV2')
import _fix_v2 as F

# rot0 焊盘半跨
DIM={}
for d in sorted(F.U):
    u=F.U[d];delta=-u['orot']
    arr=[]
    for px,py,r,n in u['pads']:
        rx,ry=F.rotpt(px,py,delta);arr.append((abs(rx)+r,abs(ry)+r))
    hx=max(max(a for a,b in arr), u['L']/2)
    hy=max(max(b for a,b in arr), u['W']/2)
    DIM[d]=(hx,hy)

def pack():
    chips=sorted(F.U,key=lambda d:-DIM[d][0])
    rows=[];cur=[];cur_right=200.0;cur_hy=0
    for d in chips:
        hx,hy=DIM[d]
        nx=cur_right+hx+(8 if cur else 0)
        if cur and nx+hx>3500:
            rows.append((cur,cur_hy));cur=[];cur_right=200.0;cur_hy=0
            nx=cur_right+hx
        cur.append((d,nx));cur_right=nx+hx;cur_hy=max(cur_hy,hy)
    if cur:rows.append((cur,cur_hy))
    # 分配y，行距=2*hy+8，从顶部开始
    y=-15.0;pos={}
    for i,(row,hy) in enumerate(rows):
        y-=hy
        for d,x in row:pos[d]=(round(x,1),round(y,1),0)
        y-=hy+12
    return pos,rows

if __name__=='__main__':
    pos,rows=pack()
    print('rows',len(rows))
    for i,(row,hy) in enumerate(rows):print(i,'hy',round(hy),row)
    s,st=F.evaluate(pos)
    print(st,'score',round(s))
    json.dump({d:{'x':pos[d][0],'y':pos[d][1],'rot':0,'layer':1} for d in sorted(pos)},
              open('tools/B06_batch/plans/B06-4_CONV2/_shelf_candidate.json','w'),indent=1)
