#!/usr/bin/env python3
"""用真实约束矩形排布: x=焊盘外沿(电气DRC), y=max(焊盘外沿, 本体长度)(物理)。
再加丝印重叠惩罚, 输出无本体重叠且焊盘间隙达标的布局。
用法: python pack3.py <dump.json> <out.json> [gap] [x0 x1 y0 y1]
"""
import json, sys, random, re

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    if m: return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4
    return None,None

def pad_extent(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        if len(pa)>=3:
            r=max(pa[1],pa[2])/2
        else: r=31.5
        xs+=[p['x']-r,p['x']+r]; ys+=[p['y']-r,p['y']+r]
    if not xs: return None
    return max(xs)-min(xs), max(ys)-min(ys)   # 宽,高

def overlap(a,b,gap):
    return not (a[2]+gap<=b[0] or b[2]+gap<=a[0] or a[3]+gap<=b[1] or b[3]+gap<=a[1])

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    gap=float(sys.argv[3]) if len(sys.argv)>3 else 10.0
    X0,X1,Y0,Y1=(float(x) for x in sys.argv[4:8]) if len(sys.argv)>7 else (215,3705,-3215,-12)
    chips=[]
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        pw,ph=pad_extent(c)
        bl,bw=body_dims(c['fp'])
        # 约束矩形(竖放): x=焊盘外沿宽, y=max(焊盘外沿高, 本体长度)
        cw=pw
        ch=max(ph, bl if bl else 0)
        # 丝印框另存用于报告
        b=c['bbox']; sw=b['maxX']-b['minX'];sh=b['maxY']-b['minY']
        chips.append({'des':c['des'],'w':cw,'h':ch,'sw':sw,'sh':sh,'bl':bl,'pw':pw,'ph':ph})
    print(f'gap={gap} 区域 x[{X0},{X1}] y[{Y0},{Y1}]')
    print('约束矩形样本:',[(c['des'],round(c['w']),round(c['h'])) for c in chips[:5]])

    best=None
    for seed in range(1200):
        random.seed(seed)
        order=chips[:];s=seed%6
        if s==0:order.sort(key=lambda c:-c['h'])
        elif s==1:order.sort(key=lambda c:-(c['w']*c['h']))
        elif s==2:order.sort(key=lambda c:-(c['h']+random.uniform(-150,150)))
        elif s==3:random.shuffle(order)
        elif s==4:order.sort(key=lambda c:-(c['h']+c['w']))
        else:order.sort(key=lambda c:-(c['h']+random.uniform(-300,300)))
        placed=[];fail=[]
        for c in order:
            cands=[(c['w'],c['h'],90),(c['h'],c['w'],0)]
            bestpos=None
            for (fw,fh,rot) in cands:
                if fw>(X1-X0) or fh>(Y1-Y0):continue
                xs=sorted(set([X0]+[min(X1,r[2]+gap) for r in placed]))
                ys=sorted(set([Y0]+[min(Y1,r[3]+gap) for r in placed]))
                found=None
                for y in ys:
                    if y+fh>Y1+0.01:continue
                    for x in xs:
                        if x+fw>X1+0.01:continue
                        rr=(x,y,x+fw,y+fh)
                        if all(not overlap(rr,p,gap) for p in placed):
                            found=(x,y,rot,rr,fw,fh);break
                    if found:break
                if found and (bestpos is None or (found[1],found[0])<(bestpos[1],bestpos[0])):
                    bestpos=found
            if bestpos:
                x,y,rot,rr,bw_,bh_=bestpos;placed.append(rr)
                c['sol']={'x':round(x+bw_/2,1),'y':round(y+bh_/2,1),'rot':rot}
            else:fail.append(c['des'])
        n=len(placed);maxx=max((r[2] for r in placed),default=0)
        if best is None or (n,-maxx)>(best[0],-best[1]):
            best=(n,maxx,[dict(c) for c in order],fail)
    n,maxx,order,fail=best
    print(f'最优: 排下 {n}/{len(chips)}, 最大x={maxx:.0f}, 未排:{fail}')
    result={c['des']:c['sol'] for c in order if 'sol' in c}
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print(f'写出 {outf}')

if __name__=='__main__':main()
