#!/usr/bin/env python3
"""真正的 2D bottom-left 装箱：逐片放到最低最左的不重叠位置，支持旋转。
用法: python pack2d.py <dump.json> <out.json> [gap] [x0 x1 y0 y1] [mode]
mode=body 用本体尺寸(封装名 L/W), mode=silk 用丝印外框(默认 silk)
"""
import json, sys, random, re

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    if not m: return None
    return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4  # L,W -> mil

def rects_overlap(a,b,gap):
    return not (a[2]+gap<=b[0] or b[2]+gap<=a[0] or a[3]+gap<=b[1] or b[3]+gap<=a[1])

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8')); outf=sys.argv[2]
    gap=float(sys.argv[3]) if len(sys.argv)>3 else 8.0
    X0,X1,Y0,Y1=(float(x) for x in sys.argv[4:8]) if len(sys.argv)>7 else (230,3700,-3210,-18)
    mode=sys.argv[8] if len(sys.argv)>8 else 'silk'
    chips=[]
    for c in data['comps']:
        if not c['des'].startswith('U'): continue
        if mode=='body':
            d=body_dims(c['fp'])
            if d: w,h=d[1],d[0]  # width=W, height=L (竖放)
            else:
                b=c['bbox']; w=b['maxX']-b['minX']; h=b['maxY']-b['minY']
        else:
            b=c['bbox']; w=b['maxX']-b['minX']; h=b['maxY']-b['minY']
        chips.append({'des':c['des'],'w':w,'h':h})
    print(f'mode={mode} gap={gap} 可用 x[{X0},{X1}] y[{Y0},{Y1}]')

    best=None
    for seed in range(600):
        random.seed(seed)
        order=chips[:]
        s=seed%5
        if s==0: order.sort(key=lambda c:-c['h'])
        elif s==1: order.sort(key=lambda c:-(c['w']*c['h']))
        elif s==2: order.sort(key=lambda c:-(c['h']+random.uniform(-120,120)))
        elif s==3: random.shuffle(order)
        else: order.sort(key=lambda c:-(c['h']+0.5*c['w']))
        placed=[]; fail=[]
        for c in order:
            cands=[(c['w'],c['h'],90),(c['h'],c['w'],0)]
            bestpos=None
            for (fw,fh,rot) in cands:
                if fw>(X1-X0) or fh>(Y1-Y0): continue
                # 候选 x,y 用已有矩形边 + 边界
                xs=sorted(set([X0]+[max(X0,r[2]+gap) for r in placed]))
                ys=sorted(set([Y0]+[max(Y0,r[3]+gap) for r in placed]))
                found=None
                for y in ys:
                    if y+fh>Y1+0.01: continue
                    for x in xs:
                        if x+fw>X1+0.01: continue
                        rr=(x,y,x+fw,y+fh)
                        if all(not rects_overlap(rr,p,gap) for p in placed):
                            found=(x,y,rot,rr); break
                    if found: break
                if found:
                    # 选 lowest-leftmost
                    if bestpos is None or (found[1],found[0])<(bestpos[1],bestpos[0]):
                        bestpos=found
            if bestpos:
                x,y,rot,rr=bestpos
                placed.append(rr); c['sol']={'x':round(x+fw/2,1),'y':round(y+fh/2,1),'rot':rot}
            else:
                fail.append(c['des'])
        n=len(placed)
        maxx=max((r[2] for r in placed),default=0)
        if best is None or (n,-maxx)>(best[0],-best[1]):
            best=(n,maxx,[dict(c) for c in order],fail)
    n,maxx,order,fail=best
    print(f'最优: 排下 {n}/{len(chips)}, 用到的最大 x={maxx:.0f} (上限 {X1}), 未排: {fail}')
    result={c['des']:c['sol'] for c in order if 'sol' in c}
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print(f'写出 {outf}')

if __name__=='__main__':
    main()
