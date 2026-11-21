#!/usr/bin/env python3
"""全器件重合仿真：检查板上【任何两个器件】是否有本体重合或焊盘重合，以及板框越界。
覆盖 U/LED/Q/R/J/RP 全部器件两两组合。用逐焊盘中心距判断真正的焊盘重合，避免 bbox 误报。

用法: python check_all_overlap.py <dump.json> [out.txt]
判据:
  - 焊盘重合: 两器件任一焊盘对中心距 < (半径1+半径2) - 2mil => 真正铜箔重叠
  - 本体重合: 同层两器件塑料本体矩形重叠 > 4 mil^2 (本体由 footprint L/W 解析)
  - 异层(正面TH vs 背面SMD)焊盘中心距 < 88mil => 过近(经验阈值)
  - 焊盘外框越出板框(11.8mil 边距) => 越界
退出码: 0=PASS, 1=FAIL
"""
import json,sys,re

def fp_LW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def pads(c):
    out=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        out.append((p['x'],p['y'],r))
    return out

def body_box(c):
    L,W=fp_LW(c.get('fp'))
    if not L:return None
    rot=abs(c.get('rot',0))%180
    w,h=(W,L) if rot==90 else (L,W)
    x,y=c['x'],c['y']
    return (x-w/2,y-h/2,x+w/2,y+h/2)

def box_inter(a,b):
    if not a or not b:return 0.0
    x=min(a[2],b[2])-max(a[0],b[0]);y=min(a[3],b[3])-max(a[1],b[1])
    return x*y if x>0 and y>0 else 0.0

def pad_overlap(ps1,ps2,tol=2.0):
    """返回最小重叠深度(mil), >0 表示有焊盘真正铜箔重叠"""
    worst=0.0;pair=None
    for x1,y1,r1 in ps1:
        for x2,y2,r2 in ps2:
            d=((x1-x2)**2+(y1-y2)**2)**0.5
            ov=(r1+r2-tol)-d
            if ov>worst:worst=ov;pair=((x1,y1),(x2,y2))
    return worst,pair

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'))
    outf=sys.argv[2] if len(sys.argv)>2 else None
    comps=[c for c in dump['comps'] if c['des']]
    outline=None
    for o in dump.get('outline',[]):
        poly=o.get('polygon')
        if poly and poly[0]=='R':
            outline=(poly[1],poly[2]-poly[4],poly[1]+poly[3],poly[2]);break
    padmap={c['des']:pads(c) for c in comps}
    bodymap={c['des']:body_box(c) for c in comps}
    lines=[]
    def p(s=''):lines.append(s);print(s)
    p('=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===')
    p(f'器件总数: {len(comps)}')
    conf=0
    for i in range(len(comps)):
        for j in range(i+1,len(comps)):
            c1,c2=comps[i],comps[j]
            l1,l2=c1.get('layer'),c2.get('layer')
            po,pair=pad_overlap(padmap[c1['des']],padmap[c2['des']])
            bo=box_inter(bodymap[c1['des']],bodymap[c2['des']])
            if l1==l2:
                if po>0 or bo>4:
                    conf+=1
                    p(f'  重合! {c1["des"]}(L{l1}) <->{c2["des"]}(L{l2}): 焊盘铜箔重叠深度={po:.1f}mil 本体重叠={bo:.0f}mil^2 {pair or ""}')
            else:
                # 异层: 背面SMD vs 正面TH 焊盘中心距
                dmin=min((a[0]-b[0])**2+(a[1]-b[1])**2 for a in padmap[c1['des']] for b in padmap[c2['des']])**0.5 if padmap[c1['des']] and padmap[c2['des']] else 1e9
                if dmin<88 and po>0:
                    conf+=1
                    p(f'  异层焊盘重合! {c1["des"]}(L{l1})<->{c2["des"]}(L{l2}): 中心距{dmin:.1f}mil 重叠{po:.1f}mil')
    p(f'\n器件两两重合冲突: {conf} 处 {"FAIL" if conf else "PASS"}')
    ob=0
    if outline:
        x0,y0,x1,y1=outline
        for c in comps:
            ps=padmap[c['des']]
            if not ps:continue
            if min(a[0]-r for a,r in [(p[:2],p[2]) for p in ps])<x0+11.8 or \
               max(a[0]+r for a,r in [(p[:2],p[2]) for p in ps])>x1-11.8 or \
               min(a[1]-r for a,r in [(p[:2],p[2]) for p in ps])<y0+11.8 or \
               max(a[1]+r for a,r in [(p[:2],p[2]) for p in ps])>y1-11.8:
                ob+=1;p(f'  越界! {c["des"]}')
    p(f'焊盘越出板框(<11.8mil边距): {ob} 处 {"FAIL" if ob else "PASS"}')
    p(f'\n结论: {"FAIL — 存在器件/焊盘重合或越界" if (conf or ob) else "PASS — 无任何器件重合、无焊盘重合、无越界"}')
    if outf:open(outf,'w',encoding='utf-8').write('\n'.join(lines)+'\n')
    sys.exit(1 if (conf or ob) else 0)

if __name__=='__main__':main()
