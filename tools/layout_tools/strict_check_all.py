#!/usr/bin/env python3
"""增强严格验证：strict_check.py 的全部判据 + 异层TH-SMD近距/重叠判据。
解决 strict_check 按layer分层漏检"正面DIP穿孔件(U,layer1)与背面SMD(Q/R,layer2)"的问题——
U是穿孔件物理上穿过背面, DRC会查TH Pad vs SMD Pad, 必须纳入。
用法: python -I strict_check_all.py <dump.json>
退出码 0=PASS, 1=FAIL
"""
import json, sys, math, re

CLEAR=6.0; EDGE=11.8; THSMD_MIN=25.0  # 同层焊盘间隙参考线6mil; TH-SMD xy外沿间隙硬线
# 注意(2026-11-21 B06-5教训): 真DRC阈值因网络/焊盘类型而异(TH Pad约7.6~9mil即报错),
# 离线6mil阈值会漏判部分真DRC Clearance。规划应尽量拉大间隙到>=10mil,但验收以真DRC为唯一最终判据。

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'))
    comps=[c for c in dump['comps']if c.get('des')]
    outline=None
    for o in dump.get('outline',[]):
        poly=o.get('polygon')
        if poly and poly[0]=='R': outline=[float(x)for x in poly[1:]];break
    if not outline: print('无板框');sys.exit(1)
    X0,Yt,W,H=outline[0],outline[1],outline[2],outline[3]
    uys=[float(c['y'])for c in comps if c['des'].startswith('U')]
    sign=1 if(sum(1 for y in uys if y>0)>=sum(1 for y in uys if y<0))else -1
    Y0,Y1=(-H,0.0)if sign==-1 else(0.0,H);X1=X0+W
    pads=[]
    for c in comps:
        for p in c.get('pins',[]):
            pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
            pads.append((float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer')))
    fail=0
    # 1 同层间隙
    v=[]
    for i in range(len(pads)):
        x1,y1,r1,n1,d1,l1=pads[i]
        for j in range(i+1,len(pads)):
            x2,y2,r2,n2,d2,l2=pads[j]
            if d1==d2 or l1!=l2:continue
            if n1 and n2 and n1==n2:continue
            if math.hypot(x1-x2,y1-y2)-r1-r2<CLEAR:v.append((d1,d2))
    print(f'[同层间隙] gap<{CLEAR}mil(参考线,规划宜>=10mil): {len(v)} 对');fail+=len(v)
    # 2 越界(J豁免)
    ob=[]
    for x,y,r,net,des,lay in pads:
        if des.startswith('J')and not des.startswith('LED'):continue
        if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE:ob.append(des)
    print(f'[越界] y符号{sign:+d} x[{X0:.0f},{X1:.0f}] y[{Y0:.0f},{Y1:.0f}]: {len(ob)} 处 (J豁免)');fail+=len(ob)
    # 3 本体
    bo=0;bmap={}
    for c in comps:
        L,W_=fpLW(c.get('fp'))
        if not L:continue
        rot=abs(c.get('rot',0))%180;w,h=(W_,L)if rot==90 else(L,W_)
        x,y=float(c['x']),float(c['y']);bmap[c['des']]=(x-w/2,y-h/2,x+w/2,y+h/2,c.get('layer'))
    ds=list(bmap)
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a,b=bmap[ds[i]],bmap[ds[j]]
            if a[4]!=b[4]:continue
            ox=min(a[2],b[2])-max(a[0],b[0]);oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4:bo+=1
    print(f'[本体] 同层重叠>4mil^2: {bo} 对');fail+=bo
    # 4 异层 TH(U,layer1) vs SMD(Q/R,layer2) xy外沿间隙
    th=[p for p in pads if p[5]==1 and p[4].startswith('U')]
    smd=[p for p in pads if p[5]==2 and p[4].startswith(('Q','R'))]
    tsv=[]
    for a in th:
        for b in smd:
            if a[3] and b[3] and a[3]==b[3]:continue
            g=math.hypot(a[0]-b[0],a[1]-b[1])-a[2]-b[2]
            if g<THSMD_MIN:tsv.append((g,a[4],b[4]))
    tsv.sort()
    over=[(g,a,b)for g,a,b in tsv if g<0]
    print(f'[异层TH-SMD] xy外沿间隙<{THSMD_MIN}mil: {len(tsv)} 对, 真实重叠(gap<0): {len(over)} 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)')
    for g,a,b in tsv[:8]:print(f'   {a}<->{b} gap={g:.1f}')
    fail+=len(over)
    print('结论: '+('FAIL' if fail else f'PASS — 全部合规(y符号{sign:+d})'))
    sys.exit(1 if fail else 0)

if __name__=='__main__':main()
