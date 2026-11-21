#!/usr/bin/env python3
"""精确计算每列容量：逐焊盘实测 y 外沿 + 本体半长"""
import json, re, collections
BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B05_batch\data\B05-1_POOL1_board.json'
d=json.load(open(BOARD,encoding='utf-8'))
comps=d['comps']
X0,Y1,W,H=[float(v) for v in next(o['polygon'] for o in d['outline'] if o['layer']==11 and o['polygon'][0]=='R')[1:5]]
Y0=Y1-H; X1=X0+W; EDGE=11.8
print(f'板框 x[{X0},{X1}] y[{Y0},{Y1}]')

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def rmax(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

us=[c for c in comps if c['des'].startswith('U')]
cols=collections.defaultdict(list)
for c in us: cols[round(c['x'],1)].append(c)

print('\n=== 每片精确 y 焊盘外沿 & 本体半长 ===')
for x in sorted(cols):
    print(f'-- col x={x:.1f} --')
    for c in sorted(cols[x],key=lambda c:-c['y']):
        L,Wd=fpLW(c['fp'])
        py=[p['y'] for p in c['pins']]
        r=max(rmax(p) for p in c['pins'])
        ymin=min(py)-max(rmax(p) for p in c['pins'] if p['y']==min(py))
        ymax=max(py)+max(rmax(p) for p in c['pins'] if p['y']==max(py))
        # 精确: 每个焊盘 y±r 取全局
        ylo=min(p['y']-rmax(p) for p in c['pins'])
        yhi=max(p['y']+rmax(p) for p in c['pins'])
        print(f"  {c['des']:8s} y={c['y']:9.2f} L={L:7.1f} halfL={L/2:6.1f} pad_y[{ylo:8.1f},{yhi:8.1f}] halfSpan={(yhi-ylo)/2:6.1f}")

print('\n=== 每列最大可用 span 与本体容量 ===')
for x in sorted(cols):
    lst=sorted(cols[x],key=lambda c:-c['y'])
    def phalf(c):
        return max(max(p['y']+rmax(p) for p in c['pins'])-c['y'], c['y']-min(p['y']-rmax(p) for p in c['pins']))
    top=lst[0];bot=lst[-1]
    topmax=-EDGE-phalf(top)   # 顶片中心上限(y负, 越接近0越高)
    botmin=Y0+EDGE+phalf(bot) # 底片中心下限
    maxspan=topmax-botmin
    Lt,_=fpLW(top['fp']);Lb,_=fpLW(bot['fp'])
    capacity=maxspan+Lt/2+Lb/2
    totalL=sum(fpLW(c['fp'])[0] for c in lst)
    print(f"x={x:8.1f} n={len(lst)} top={top['des']} bot={bot['des']} topmax={topmax:8.1f} botmin={botmin:8.1f} maxspan={maxspan:8.1f} endhalf={(Lt+Lb)/2:7.1f} 容量={capacity:8.1f} 现有本体和={totalL:8.1f} 余量={capacity-totalL:8.1f}")
