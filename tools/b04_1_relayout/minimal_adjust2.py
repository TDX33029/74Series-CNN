#!/usr/bin/env python3
"""最小总位移重排：仅沿 y 微调，保持 x/顺序不变。
求 d_i 使相邻本体间距 >= (L_i+L_j)/2+gap 且都在板内，最小化 sum|d_i|。
1维凸优化：d_i = d_1 - cumsum(eff_deficit)，对 d_1 在区间内取中位数最优。
用法: python minimal_adjust2.py <dump.json> <out.json> [gap] [y_top y_bottom]
"""
import json,sys,re,collections

def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else None

def pad_span(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r,p['x']+r];ys+=[p['y']-r,p['y']+r]
    return max(ys)-min(ys)

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    gap=float(sys.argv[3]) if len(sys.argv)>3 else 2.0
    YTOP=float(sys.argv[4]) if len(sys.argv)>4 else -4.0
    YBOT=float(sys.argv[5]) if len(sys.argv)>5 else -3224.0
    cols=collections.defaultdict(list)
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        cols[round(c['x'])].append({'des':c['des'],'y':c['y'],'x':c['x'],
                                    'L':body_L(c['fp']),'ph':pad_span(c),'rot':c['rot']})
    result={};total_abs=0;maxabs=0
    print(f'=== 最小位移重排 (gap={gap}, 板内 y[{YBOT},{YTOP}]) ===')
    for x in sorted(cols):
        items=sorted(cols[x],key=lambda t:-t['y'])
        n=len(items)
        # 有效缺口(仅当当前间距不足时)
        eff=[]
        for i in range(n-1):
            req=(items[i]['L']+items[i+1]['L'])/2+gap
            cur=items[i]['y']-items[i+1]['y']
            eff.append(max(req-cur,0.0))
        # cum[k] = d_{k} - d_1  (k=0..n-1)
        cum=[0.0]
        for v in eff:cum.append(cum[-1]-v)
        # 边界: d_i ∈ [lo_i, hi_i]
        lo=[];hi=[]
        for i,t in enumerate(items):
            lo.append(YBOT+t['ph']/2 - t['y'])
            hi.append(YTOP-t['ph']/2 - t['y'])
        # d_i = d1 + cum[i] -> d1 ∈ [lo[i]-cum[i], hi[i]-cum[i]]
        A=max(lo[i]-cum[i] for i in range(n))
        B=min(hi[i]-cum[i] for i in range(n))
        if A>B:
            print(f'列 x={x}: 不可行! A={A:.1f}>B={B:.1f}');gap_used=gap
            # 退化为 gap=0 重算
            eff=[max((items[i]['L']+items[i+1]['L'])/2-(items[i]['y']-items[i+1]['y']),0.0) for i in range(n-1)]
            cum=[0.0]
            for v in eff:cum.append(cum[-1]-v)
            lo=[];hi=[]
            for i,t in enumerate(items):
                lo.append(YBOT+t['ph']/2-t['y']);hi.append(YTOP-t['ph']/2-t['y'])
            A=max(lo[i]-cum[i] for i in range(n));B=min(hi[i]-cum[i] for i in range(n))
        # 目标: min sum|d1+cum[i]| -> 取 -cum 的中位数, clamp 到 [A,B]
        vals=sorted(-c for c in cum)
        m=vals[len(vals)//2] if len(vals)%2 else (vals[len(vals)//2-1]+vals[len(vals)//2])/2
        d1=min(max(m,A),B)
        ds=[d1+cum[i] for i in range(n)]
        moves=[]
        for i,t in enumerate(items):
            ny=t['y']+ds[i]
            result[t['des']]={'x':t['x'],'y':round(ny,1),'rot':t['rot']}
            moves.append((t['des'],t['y'],ny,ds[i]))
            total_abs+=abs(ds[i]);maxabs=max(maxabs,abs(ds[i]))
        # 验证该列相邻间距
        mind=1e9
        for i in range(n-1):
            mind=min(mind,(moves[i][2]-moves[i+1][2])-(items[i]['L']+items[i+1]['L'])/2)
        print(f'列 x={x}: {n}片 最小本体净间隙={mind:.1f}mil')
        for des,oy,ny,d in moves:
            print(f'    {des:8s} y {oy:8.1f} -> {ny:8.1f}  Δ={d:+7.1f}')
    print(f'\n写出 {outf} ({len(result)}片), 总位移={total_abs:.0f}mil, 平均={total_abs/len(result):.1f}mil, 最大={maxabs:.1f}mil')
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)

if __name__=='__main__':main()
