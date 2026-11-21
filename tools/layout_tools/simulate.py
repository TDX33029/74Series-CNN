#!/usr/bin/env python3
"""PCB 布局模拟仿真：对候选坐标做几何+电气全面验证并输出 SVG 预览。
用法: python simulate.py <current_dump.json> <layout.json> <report.md> <preview.svg>
检查: 约束矩形重叠 / 焊盘电气间隙 / 本体物理重叠 / 板框越界 / 排针与LED避让 / 丝印重叠统计
"""
import json, sys, re, math

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    if m: return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4
    return None,None

def pad_extent(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r,p['x']+r];ys+=[p['y']-r,p['y']+r]
    return (max(xs)-min(xs),max(ys)-min(ys)) if xs else (0,0)

def rect_cxcy(cx,cy,w,h): return (cx-w/2,cy-h/2,cx+w/2,cy+h/2)
def ov(a,b):
    x=min(a[2],b[2])-max(a[0],b[0]);y=min(a[3],b[3])-max(a[1],b[1])
    return (x*y) if (x>0 and y>0) else 0.0

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'))
    layout=json.load(open(sys.argv[2],encoding='utf-8'))
    rpt=sys.argv[3];svgf=sys.argv[4]
    comps={c['des']:c for c in dump['comps']}
    # 板框从 dump 实测解析(不硬编码): ["R",rx,ry,w,h,0,0] -> x[rx,rx+w], y[ry-h,ry]
    BX0=BY0=BX1=BY1=0.0
    for o in dump.get('outline',[]):
        poly=o.get('polygon')
        if poly and poly[0]=='R':
            BX0,BY1=float(poly[1]),float(poly[2])
            BX1,BY0=BX0+float(poly[3]),BY1-float(poly[4])
            break
    R={}   # 约束矩形 (焊盘外沿 x 本体长)
    B={}   # 本体矩形
    S={}   # 丝印矩形
    P={}   # 焊盘外沿矩形
    for des,v in layout.items():
        c=comps[des];pw,ph=pad_extent(c);bl,bw=body_dims(c['fp'])
        b=c['bbox'];sw=b['maxX']-b['minX'];sh=b['maxY']-b['minY']
        if v['rot']==90:
            cw,ch=pw,max(ph,bl or 0)
            bw_,bh_=bw,bl
            pw_,ph_=pw,ph
            sw_,sh_=sw,sh
        else:
            cw,ch=max(ph,bl or 0),pw
            bw_,bh_=bl,bw
            pw_,ph_=ph,pw
            sw_,sh_=sh,sw
        R[des]=rect_cxcy(v['x'],v['y'],cw,ch)
        B[des]=rect_cxcy(v['x'],v['y'],bw_,bh_)
        P[des]=rect_cxcy(v['x'],v['y'],pw_,ph_)
        S[des]=rect_cxcy(v['x'],v['y'],sw_,sh_)

    lines=[];fail=0
    def p(s=''):lines.append(s);print(s)
    p('# PCB 布局模拟仿真报告\n')
    p(f'芯片数: {len(layout)} ; 板框(实测) x[{BX0:.0f},{BX1:.0f}] y[{BY0:.0f},{BY1:.0f}]\n')

    # 1 约束矩形重叠
    p('## 1. 约束矩形(焊盘外沿×本体长)重叠  [必须=0]')
    n=0
    ds=sorted(R)
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a=ov(R[ds[i]],R[ds[j]])
            if a>0.01:
                n+=1;p(f'  OVERLAP {ds[i]} <-> {ds[j]} 面积={a:.0f}')
    p(f'  结果: {n} 处重叠 {"FAIL" if n else "PASS"}\n');fail+=n

    # 2 焊盘电气间隙 (<6mil)
    p('## 2. 焊盘外沿间隙 <6mil  [DRC 必须=0]')
    n=0
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a=P[ds[i]];b=P[ds[j]]
            dx=max(b[0]-a[2],a[0]-b[2],0);dy=max(b[1]-a[3],a[1]-b[3],0)
            gap=(dx*dx+dy*dy)**0.5
            if gap<6:
                n+=1;p(f'  TOO CLOSE {ds[i]} <-> {ds[j]} gap={gap:.1f}mil')
    p(f'  结果: {n} 处焊盘间隙违规 {"FAIL" if n else "PASS"}\n');fail+=n

    # 3 本体物理重叠
    p('## 3. 塑料本体(Body)重叠  [必须=0]')
    n=0
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a=ov(B[ds[i]],B[ds[j]])
            if a>0.01:
                n+=1;p(f'  BODY OVERLAP {ds[i]} <-> {ds[j]} 面积={a:.0f}')
    p(f'  结果: {n} 处本体重叠 {"FAIL" if n else "PASS"}\n');fail+=n

    # 4 板框越界
    p('## 4. 板框越界  [必须=0]')
    n=0
    for des in ds:
        a=P[des]   # DRC 只约束焊盘到板框(用实测板框+11.8mil边距)
        if a[0]<BX0+11.8 or a[2]>BX1-11.8 or a[1]<BY0+11.8 or a[3]>BY1-11.8:
            n+=1;p(f'  OUT OF BOARD {des} rect={tuple(round(x) for x in a)}')
    p(f'  结果: {n} 处越界 {"FAIL" if n else "PASS"}\n');fail+=n

    # 5 排针 J / LED 避让 (焊盘外沿 vs J/LED 焊盘外沿)
    p('## 5. 排针J / LED 避让 (焊盘外沿间隙>=6mil)')
    n=0
    fixed=[c for c in dump['comps'] if c['des'].startswith(('J','LED'))]
    frect={}
    for c in fixed:
        pw,ph=pad_extent(c)
        frect[c['des']]=rect_cxcy(c['x'],c['y'],pw,ph)
    for des in ds:
        a=P[des]
        for fd,fa in frect.items():
            dx=max(fa[0]-a[2],a[0]-fa[2],0);dy=max(fa[1]-a[3],a[1]-fa[3],0)
            gap=(dx*dx+dy*dy)**0.5
            if gap<6:
                n+=1;p(f'  TOO CLOSE {des} <-> {fd} gap={gap:.1f}mil')
    p(f'  结果: {n} 处冲突 {"FAIL" if n else "PASS"}\n');fail+=n

    # 6 丝印重叠统计(仅报告, 允许)
    p('## 6. 丝印外框重叠统计 (仅提示, 不影响电气/物理)')
    n=0;worst=[]
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a=ov(S[ds[i]],S[ds[j]])
            if a>0.01:
                n+=1;worst.append((a,ds[i],ds[j]))
    worst.sort(reverse=True)
    p(f'  丝印重叠对数: {n}（仅提示）')
    for a,d1,d2 in worst[:10]:p(f'    {d1}<->{d2}: {a:.0f} mil^2')
    p('')

    p('## 结论: '+('FAIL（需修复上面 FAIL 项）' if fail else 'PASS — 可安全应用到 EDA'))

    # SVG 预览 (坐标翻转: y 取负)
    W,H=BX1-BX0,BY1-BY0
    sc=0.22;ox,oy=20,20
    def tx(x):return ox+(x-BX0)*sc
    def ty(y):return oy+(BY1-y)*sc
    sv=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W*sc+40:.0f}" height="{H*sc+40:.0f}" viewBox="0 0 {W*sc+40:.0f} {H*sc+40:.0f}">',
        '<rect width="100%" height="100%" fill="#0d1117"/>']
    def box(r,color,fill,label=None):
        x0,y0,x1,y1=r
        sv.append(f'<rect x="{tx(x0):.1f}" y="{ty(y1):.1f}" width="{(x1-x0)*sc:.1f}" height="{(y1-y0)*sc:.1f}" fill="{fill}" stroke="{color}" stroke-width="1"/>')
        if label:sv.append(f'<text x="{tx((x0+x1)/2):.1f}" y="{ty((y0+y1)/2):.1f}" fill="#fff" font-size="9" text-anchor="middle" dominant-baseline="middle">{label}</text>')
    box((BX0,BY0,BX1,BY1),'#444','none')
    for des in ds:box(S[des],'#58a6ff','#1f3a5f55',des.replace('U','U'))
    for c in fixed:box(frect[c['des']],'#f0883e','#5a3a1f55',c['des'][:8])
    sv.append('</svg>')
    open(svgf,'w',encoding='utf-8').write('\n'.join(sv))
    open(rpt,'w',encoding='utf-8').write('\n'.join(lines)+'\n')
    print(f'\n写出 {rpt} 和 {svgf}')
    sys.exit(1 if fail else 0)

if __name__=='__main__':main()
