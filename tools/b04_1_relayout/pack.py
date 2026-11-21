#!/usr/bin/env python3
"""2D 排布优化：把 33 片芯片丝印外框无重叠排进板内，尝试旋转，最小化使用宽度。
输出: packed.json = {des:{x,y,rot}}  (rot=90 竖放, 0 横放)
用法: python pack.py <current_dump.json> <out.json> [gap] [xmin] [xmax] [ymin] [ymax]
"""
import json, sys, random

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'))
    outf=sys.argv[2]
    gap=float(sys.argv[3]) if len(sys.argv)>3 else 8.0
    X0=float(sys.argv[4]) if len(sys.argv)>4 else 230.0
    X1=float(sys.argv[5]) if len(sys.argv)>5 else 3700.0
    Y0=float(sys.argv[6]) if len(sys.argv)>6 else -3210.0
    Y1=float(sys.argv[7]) if len(sys.argv)>7 else -18.0
    H=Y1-Y0
    chips=[]
    for c in data['comps']:
        if not c['des'].startswith('U'): continue
        b=c['bbox']; w=b['maxX']-b['minX']; h=b['maxY']-b['minY']
        chips.append({'des':c['des'],'w':w,'h':h})
    print(f'板内可用: x[{X0},{X1}] 宽{X1-X0:.0f}, y[{Y0},{Y1}] 高{H:.0f}, gap={gap}')

    # 尝试多种排序策略 + 随机扰动，取排下芯片最多、使用宽度最小的解
    best=None
    for seed in range(400):
        random.seed(seed)
        order=chips[:]
        strategy=seed%4
        if strategy==0: order.sort(key=lambda c:-(c['h']))
        elif strategy==1: order.sort(key=lambda c:-(c['w']*c['h']))
        elif strategy==2: order.sort(key=lambda c:-(c['h']+random.uniform(-80,80)))
        else: random.shuffle(order)

        cols=[]  # each {x, chips:[(des,cy,w,h)]}
        for c in order:
            # 竖放 (rot90): footprint w x h ; 横放 (rot0): footprint h x w
            cands=[(c['w'],c['h'],90),(c['h'],c['w'],0)]
            placed=False
            bestscore=None
            for ci,col in enumerate(cols):
                cw,ch,rot=cands[0]  # 默认竖放优先
                # 尝试两种朝向在该列的放置
                for (fw,fh,r) in cands:
                    # 该列宽需 >= fw
                    needw=max(col['w'],fw)+ (gap if col['chips'] else 0)
                    if needw>(X1-X0): continue
                    # 在列内找 y 位置：col.chips 已按 bottom-top 排
                    occupied=sorted(col['chips'],key=lambda t:t['cy']-t['fh']/2)  # by bottom asc
                    # 从底向上堆叠
                    cursor=Y0
                    newcy=None
                    for t in occupied:
                        top=t['cy']+t['fh']/2
                        # 尝试放到 cursor..t.bottom 之间
                        slot=t['cy']-t['fh']/2 - cursor
                        if slot>=fh:
                            newcy=cursor+fh/2; break
                        cursor=top+gap
                    if newcy is None:
                        newcy=cursor+fh/2
                        if newcy+fh/2>Y1: continue
                    if newcy-fh/2<Y0: continue
                    # 用最大填充度打分
                    score=len(col['chips'])
                    if bestscore is None or score>bestscore:
                        bestscore=score
                        chosen=(ci,fw,fh,r,newcy,needw)
            if bestscore is None:
                # 新开列，竖放
                fw,fh,r=cands[0]
                if fh>H or fw>(X1-X0): continue
                cols.append({'w':fw,'chips':[{'des':c['des'],'cy':Y0+fh/2,'fw':fw,'fh':fh,'rot':r}]})
            else:
                ci,fw,fh,r,newcy,needw=chosen
                col=cols[ci]; col['w']=needw
                col['chips'].append({'des':c['des'],'cy':newcy,'fw':fw,'fh':fh,'rot':r})

        nplaced=sum(len(col['chips']) for col in cols)
        usedw=sum(col['w'] for col in cols)+gap*(len(cols)-1) if cols else 0
        if best is None or (nplaced,-usedw)>(best[0],-best[1]):
            best=(nplaced,usedw,cols,seed)

    nplaced,usedw,cols,seed=best
    print(f'最优: seed={seed} 排下 {nplaced}/{len(chips)} 片, 使用宽度 {usedw:.0f} (可用 {X1-X0:.0f}), 列数 {len(cols)}')
    result={}
    x=X0
    for col in cols:
        for t in col['chips']:
            cx=x+t['fw']/2
            result[t['des']]={'x':round(cx,1),'y':round(t['cy'],1),'rot':t['rot']}
        x+=col['w']+gap
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print(f'写出 {outf}')

if __name__=='__main__':
    main()
