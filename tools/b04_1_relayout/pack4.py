#!/usr/bin/env python3
"""混合排布: 优先丝印外框零重叠, 放不下再用真实约束矩形(焊盘外沿x本体长)填空。
输出 {des:{x,y,rot}} 以及每片使用的模式。
用法: python pack4.py <dump.json> <out.json> [silk_gap] [relax_gap] [x0 x1 y0 y1]
"""
import json,sys,random,re

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pad_extent(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r,p['x']+r];ys+=[p['y']-r,p['y']+r]
    return (max(xs)-min(xs),max(ys)-min(ys)) if xs else (0,0)
def ov(a,b,g):return not(a[2]+g<=b[0] or b[2]+g<=a[0] or a[3]+g<=b[1] or b[3]+g<=a[1])

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    sg=float(sys.argv[3]) if len(sys.argv)>3 else 0.0
    rg=float(sys.argv[4]) if len(sys.argv)>4 else 8.0
    X0,X1,Y0,Y1=(float(x) for x in sys.argv[5:9]) if len(sys.argv)>8 else (215,3705,-3215,-12)
    chips=[]
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        b=c['bbox'];sw=b['maxX']-b['minX'];sh=b['maxY']-b['minY']
        pw,ph=pad_extent(c);bl,bw=body_dims(c['fp'])
        chips.append({'des':c['des'],'silk':(sw,sh),'relax':(pw,max(ph,bl or 0))})
    best=None
    for seed in range(1500):
        random.seed(seed);order=chips[:];s=seed%5
        if s==0:order.sort(key=lambda c:-c['silk'][1])
        elif s==1:order.sort(key=lambda c:-(c['silk'][0]*c['silk'][1]))
        elif s==2:order.sort(key=lambda c:-(c['silk'][1]+random.uniform(-150,150)))
        elif s==3:random.shuffle(order)
        else:order.sort(key=lambda c:-(c['silk'][1]+c['silk'][0]))
        placed=[];modes={};fail=[]
        for c in order:
            done=False
            for mode,dims,gap in (('silk',c['silk'],sg),('relax',c['relax'],rg)):
                sw,sh=dims
                for (fw,fh,rot) in ((sw,sh,90),(sh,sw,0)):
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
                    if found and (done is False or (found[1],found[0])<(done[1],done[0])):
                        done=found;usemode=mode
                if done:break
            if done:
                x,y,rot,rr,fw,fh=done;placed.append(rr)
                c['sol']={'x':round(x+fw/2,1),'y':round(y+fh/2,1),'rot':rot}
                modes[c['des']]=usemode
            else:fail.append(c['des'])
        n=len(placed);nsilk=sum(1 for m in modes.values() if m=='silk')
        if best is None or (n,nsilk)>(best[0],best[1]):
            best=(n,nsilk,[dict(c) for c in order],dict(modes),fail)
    n,nsilk,order,modes,fail=best
    print(f'最优: 排下 {n}/{len(chips)}, 丝印模式 {nsilk} 片, relax 模式 {n-nsilk} 片, 未排 {fail}')
    print('relax:',[d for d,m in modes.items() if m=='relax'])
    result={c['des']:c['sol'] for c in order if 'sol' in c}
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump(modes,open(outf+'.modes','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('写出',outf)
if __name__=='__main__':main()
