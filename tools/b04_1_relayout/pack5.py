#!/usr/bin/env python3
"""收缩丝印框 m mil/边 作为放置矩形，追求最大 m 使 33 片全放下，同时保证本体/焊盘不重叠。
用法: python pack5.py <dump> <out> [shrink_m] [gap] [x0 x1 y0 y1]
"""
import json,sys,random,re

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pad_extent(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r,p['x']+r];ys+=[p['y']-r,p['y']+r]
    return (max(xs)-min(xs),max(ys)-min(ys)) if xs else (0,0)
def ov(a,b,g):return not(a[2]+g<=b[0] or b[2]+g<=a[0] or a[3]+g<=b[1] or b[3]+g<=a[1])

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    m=float(sys.argv[3]) if len(sys.argv)>3 else 10.0
    gap=float(sys.argv[4]) if len(sys.argv)>4 else 4.0
    X0,X1,Y0,Y1=(float(x) for x in sys.argv[5:9]) if len(sys.argv)>8 else (215,3760,-3215,-12)
    chips=[]
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        b=c['bbox'];sw=b['maxX']-b['minX'];sh=b['maxY']-b['minY']
        pw,ph=pad_extent(c);bl,bw=body_dims(c['fp'])
        # 收缩后的矩形, 但不得小于 本体 或 焊盘外沿 (保证物理/电气)
        w=max(sw-2*m, pw, bw or 0)
        h=max(sh-2*m, ph, bl or 0)
        chips.append({'des':c['des'],'w':w,'h':h,'sw':sw,'sh':sh})
    print(f'shrink={m} gap={gap} 区域 x[{X0},{X1}] y[{Y0},{Y1}]')
    best=None
    for seed in range(1500):
        random.seed(seed);order=chips[:];s=seed%5
        if s==0:order.sort(key=lambda c:-c['h'])
        elif s==1:order.sort(key=lambda c:-(c['w']*c['h']))
        elif s==2:order.sort(key=lambda c:-(c['h']+random.uniform(-150,150)))
        elif s==3:random.shuffle(order)
        else:order.sort(key=lambda c:-(c['h']+c['w']))
        placed=[];fail=[]
        for c in order:
            bestpos=None
            for (fw,fh,rot) in ((c['w'],c['h'],90),(c['h'],c['w'],0)):
                if fw>(X1-X0) or fh>(Y1-Y0):continue
                xs=sorted(set([X0]+[min(X1,r[2]+gap) for r in placed]))
                ys=sorted(set([Y0]+[min(Y1,r[3]+gap) for r in placed]))
                found=None
                for y in ys:
                    if y+fh>Y1+0.01:continue
                    for x in xs:
                        if x+fw>X1+0.01:continue
                        rr=(x,y,x+fw,y+fh)
                        if all(not ov(rr,p,gap) for p in placed):
                            found=(x,y,rot,rr,fw,fh);break
                    if found:break
                if found and (bestpos is None or (found[1],found[0])<(bestpos[1],bestpos[0])):bestpos=found
            if bestpos:
                x,y,rot,rr,fw,fh=bestpos;placed.append(rr)
                c['sol']={'x':round(x+fw/2,1),'y':round(y+fh/2,1),'rot':rot}
            else:fail.append(c['des'])
        n=len(placed)
        if best is None or (n,-len(fail))>(best[0],-best[2]):best=(n,[dict(c) for c in order],len(fail))
    n,order,nfail=best
    print(f'最优: {n}/{len(chips)}, 未排 {fail}')
    json.dump({c['des']:c['sol'] for c in order if 'sol' in c},open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__':main()
