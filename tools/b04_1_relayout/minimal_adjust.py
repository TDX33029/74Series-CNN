#!/usr/bin/env python3
"""最小改动重排：只沿 y 微调同列相邻 DIP 芯片，保持 x/顺序/列中心不变。
根因：列内 y 间距 < 芯片塑料本体长度(footprint L)，导致物理本体碰撞(DRC 不报)。
策略：每列相邻间距 = (L_i+L_j)/2 + gap；gap 从大到小取能放入板内的最大值；整列居中于原中心。
用法: python minimal_adjust.py <dump.json> <out.json> [y_top y_bottom]
"""
import json,sys,re,collections

def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else None

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    YTOP=float(sys.argv[3]) if len(sys.argv)>3 else -8.0     # 板顶内侧(靠y=0)
    YBOT=float(sys.argv[4]) if len(sys.argv)>4 else -3220.0  # 板底内侧
    avail=YTOP-YBOT  # 正数
    cols=collections.defaultdict(list)
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        L=body_L(c['fp'])
        cols[round(c['x'])].append({'des':c['des'],'y':c['y'],'x':c['x'],'L':L,'rot':c['rot']})

    result={}
    print('=== 最小改动重排 (仅沿 y) ===')
    for x in sorted(cols):
        items=sorted(cols[x],key=lambda t:-t['y'])   # 上->下
        n=len(items)
        Lsum=sum(t['L'] for t in items)
        old_center=sum(t['y'] for t in items)/n
        # 找最大可行 gap
        best_gap=None
        g=20.0
        while g>=0:
            total=Lsum+(n-1)*g
            if total<=avail: best_gap=g;break
            g-=0.5
        if best_gap is None: best_gap=0.0;total=Lsum
        else: total=Lsum+(n-1)*best_gap
        # 居中放置: 顶边 y_top_new = old_center + total/2
        top=min(YTOP, old_center+total/2)
        # 若超出底部则上移
        if top-total<YBOT: top=YBOT+total
        y=top
        moves=[]
        for i,t in enumerate(items):
            newy=y - t['L']/2
            moves.append((t['des'],t['y'],newy,newy-t['y']))
            result[t['des']]={'x':t['x'],'y':round(newy,1),'rot':t['rot']}
            if i<n-1:
                y -= (t['L']+items[i+1]['L'])/2 + best_gap
        print(f'列 x={x}: {n}片 本体总长={Lsum:.0f} gap={best_gap:.1f} 占用={total:.0f}/{avail:.0f}')
        for des,oy,ny,d in moves:
            print(f'    {des:8s} y {oy:8.1f} -> {ny:8.1f}  Δ={d:+7.1f}')

    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    allmove=[abs(v['y']-next(c['y'] for c in data['comps'] if c['des']==k)) for k,v in result.items()]
    print(f'\n写出 {outf} ({len(result)}片), 平均位移={sum(allmove)/len(allmove):.1f}mil, 最大位移={max(allmove):.1f}mil')

if __name__=='__main__':main()
