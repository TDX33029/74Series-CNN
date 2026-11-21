#!/usr/bin/env python3
"""保持列x/顺序不变, 每列取最大可行 y 间隙(>=target 时用 target, 否则压到板内最大),
最小总位移重排。用法: python gap_max.py <dump.json> <out.json> [target_gap]
"""
import json,sys,re,collections

def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else None

def main():
    data=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
    TARGET=float(sys.argv[3]) if len(sys.argv)>3 else 12.0
    YTOP=-16.0;YBOT=-3212.0
    cols=collections.defaultdict(list)
    for c in data['comps']:
        if not c['des'].startswith('U'):continue
        # 焊盘纵向跨度(板框约束)
        ys=[]
        for p in c['pins']:
            pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
            ys+=[p['y']-r,p['y']+r]
        ph=max(ys)-min(ys)
        cols[round(c['x'])].append({'des':c['des'],'y':c['y'],'x':c['x'],
                                    'L':body_L(c['fp']),'ph':ph,'rot':c['rot']})
    result={};tot_abs=0
    print(f'=== 最大间隙重排 (目标 {TARGET}mil, 板内 y[{YBOT},{YTOP}]) ===')
    for x in sorted(cols):
        items=sorted(cols[x],key=lambda t:-t['y'])
        n=len(items);sumL=sum(t['L'] for t in items)
        # 最大可行 gap (受板高约束) 与 焊盘边距
        maxgap=(3216.2-11.8-8-sumL)/(n-1) if n>1 else TARGET  # 留8mil总边距
        gap=min(TARGET,maxgap)
        gap=max(gap,0.0)
        # 有效缺口
        eff=[max((items[i]['L']+items[i+1]['L'])/2+gap-(items[i]['y']-items[i+1]['y']),0.0) for i in range(n-1)]
        cum=[0.0]
        for v in eff:cum.append(cum[-1]-v)
        lo=[];hi=[]
        for t in items:
            lo.append(YBOT+t['ph']/2-t['y']);hi.append(YTOP-t['ph']/2-t['y'])
        A=max(lo[i]-cum[i] for i in range(n));B=min(hi[i]-cum[i] for i in range(n))
        vals=sorted(-c for c in cum)
        med=vals[len(vals)//2] if len(vals)%2 else (vals[len(vals)//2-1]+vals[len(vals)//2])/2
        d1=min(max(med,A),B) if A<=B else A
        for i,t in enumerate(items):
            ny=t['y']+d1+cum[i]
            result[t['des']]={'x':t['x'],'y':round(ny,1),'rot':t['rot']}
            tot_abs+=abs(d1+cum[i])
        # 实际最小间隙
        ys=[result[t['des']]['y'] for t in items]
        mingap=min((ys[i]-ys[i+1])-(items[i]['L']+items[i+1]['L'])/2 for i in range(n-1)) if n>1 else 0
        print(f'  x={x}: {n}片 gap目标={TARGET:.0f} 实得间隙={mingap:.1f} (本体总长{sumL:.0f})')
    print(f'\n写出 {outf}, 总位移={tot_abs:.0f}mil, 平均={tot_abs/len(result):.1f}')
    json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)

if __name__=='__main__':main()
