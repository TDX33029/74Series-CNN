#!/usr/bin/env python3
"""阶段2重做求解器 v2：保持原7列安全x坐标 + 1片水平件，重排25片U。
硬约束：本体间隙>=g、板框内、跨列不冲突、水平件与相邻列隔离；目标：排针偏差最小。"""
import json, re, math, random, collections

BOARD='tools/B06_batch/data/B06-4_CONV2_board.json'
b=json.load(open(BOARD,encoding='utf-8'))

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

info={}
for c in b['comps']:
    if not c['des'].startswith('U'):continue
    L,W=fpLW(c['fp'])
    r=max(max((p.get('pad') or [0,63,63])[1],(p.get('pad') or [0,63,63])[2])/2 for p in c['pins'])
    Ep=max(abs(p['y']-c['y']) for p in c['pins'])+r
    info[c['des']]={'L':L,'Ep':Ep,'r':r,'rot':c.get('rot',0)}

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
for des in info:
    c=next(c for c in b['comps'] if c['des']==des)
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    info[des]['jnets']=len(jn)
    info[des]['ideal']=sum(net_y[n] for n in jn)/len(jn) if jn else None

COLS=[450.0,865.0,1265.0,1667.7,2085.2,2512.7,3078.0]
YTOP=-11.8; YBOT=-3216.55
HORIZ='U8140'
HEpY=196.8; HEpX=331.5; HX=1900.0
VERT=sorted(d for d in info if d!=HORIZ)
ALL=sorted(info)

def place(order,g,hmode):
    """hmode: (bottom|top, affected cols) 或 None。返回ys或None。"""
    n=len(order); ys=[]
    for k,des in enumerate(order):
        d=info[des];ideal=d['ideal'] if d['ideal'] is not None else -1600.0
        y=min(max(ideal,YBOT+d['Ep']),YTOP-d['Ep'])
        if k>0:
            sep=(info[order[k-1]]['L']+d['L'])/2+g
            y=min(y,ys[-1]-sep)
        ys.append(y)
    delta=max(0.0,(YBOT+info[order[-1]]['Ep'])-ys[-1])
    ys=[y+delta for y in ys]
    if ys[0]>YTOP-info[order[0]]['Ep']+1e-6:return None
    if any(ys[i]-ys[i+1] < (info[order[i]]['L']+info[order[i+1]]['L'])/2+g-1e-6 for i in range(n-1)):
        return None
    return ys

def dev_of(cols_res):
    tot=0.0
    for order,ys in cols_res:
        for des,y in zip(order,ys):
            ideal=info[des]['ideal']
            if ideal is not None:tot+=abs(y-ideal)
    return tot

def solve(g, hpos, affected, iterations=40000, seed=11):
    """hpos: 'bottom' 或 'top'; affected: 水平件覆盖的列索引集合"""
    rnd=random.Random(seed)
    # 初始：按理想y分配到7列，尽量均衡
    best=None;bestdev=1e18
    # 随机初始分配
    for restart in range(6):
        buckets=[[] for _ in range(7)]
        # 贪心：把chip放进当前"高度"最小的列
        order_chips=sorted(VERT,key=lambda d: -(info[d]['ideal'] if info[d]['ideal'] is not None else -1600))
        heights=[0.0]*7
        for des in order_chips:
            k=min(range(7),key=lambda i:(heights[i],rnd.random()))
            buckets[k].append(des); heights[k]+=info[des]['L']+30
        # 局部搜索
        cur=[sorted(bk,key=lambda d: (info[d]['ideal'] if info[d]['ideal'] is not None else -1600.0),reverse=True) for bk in buckets]
        def eval_cfg(cfg):
            res=[]
            for ci,order in enumerate(cfg):
                ys=place(order,g,None)
                if ys is None:return None
                if ci in affected:
                    if hpos=='bottom':
                        if ys[-1] < (HY_LIMIT+info[order[-1]]['Ep']):return None
                    else:
                        if ys[0] > (HY_LIMIT_TOP-info[order[0]]['Ep']):return None
                res.append((order,ys))
            return res
        cval=eval_cfg(cur)
        cdev=dev_of(cval) if cval else 1e18
        for it in range(iterations//6):
            new=[list(x) for x in cur]
            if rnd.random()<0.75:
                a,b=rnd.sample(range(7),2)
                if new[a] and new[b]:
                    ia=rnd.randrange(len(new[a]));ib=rnd.randrange(len(new[b]))
                    new[a][ia],new[b][ib]=new[b][ib],new[a][ia]
            else:
                ci=rnd.randrange(7); rnd.shuffle(new[ci])
            nv=eval_cfg(new)
            if nv is None:continue
            nd=dev_of(nv)
            if nd<cdev or rnd.random()<math.exp(-(nd-cdev)/max(1.0,cdev*0.02/(1+it/2000))):
                cur,new,cdev=new,nv,nd
        if cdev<bestdev:
            bestdev=cdev;best=cval
    return bestdev,best

def build_layout(best,hpos,hy):
    lay={}
    for ci,(order,ys) in enumerate(best):
        for des,y in zip(order,ys):
            lay[des]={'x':COLS[ci],'y':round(y,1),'rot':90,'layer':1}
    lay[HORIZ]={'x':HX,'y':round(hy,1),'rot':0,'layer':1}
    return lay

if __name__=='__main__':
    results=[]
    for hpos,hy,limit_b,limit_t in [('bottom',-3019.0,-3019.0+HEpY+6.0,None),
                                     ('top',-209.0,None,-209.0-HEpY-6.0)]:
        HY=hy; HY_LIMIT=limit_b; HY_LIMIT_TOP=limit_t
        for affected in [{3,4},{1,2},{4,5},{5,6},{0,1},{2,3},{6}]:
            for g in [10.0,8.0,6.0]:
                bd,best=solve(g,hpos,affected,iterations=24000,seed=13)
                if best is None:continue
                results.append((bd,g,hpos,tuple(sorted(affected)),best))
                print(f'h={hpos:6s} cols={sorted(affected)} g={g:4.1f} dev={bd:8.0f}')
    results.sort(key=lambda r:r[0])
    print('\n=== TOP 5 ===')
    for bd,g,hpos,aff,best in results[:5]:
        print(f'dev={bd:.0f} g={g} h={hpos} cols={aff}')
    bd,g,hpos,aff,best=results[0]
    hy=-3019.0 if hpos=='bottom' else -209.0
    lay=build_layout(best,hpos,hy)
    print('\nBEST LAYOUT:')
    for d in sorted(lay):print(f'  {d:8s} x={lay[d]["x"]:7.1f} y={lay[d]["y"]:8.1f} rot={lay[d]["rot"]}')
    json.dump({'layout':lay,'dev':bd,'g':g,'hpos':hpos,'affected':list(aff)},
              open('tools/B06_batch/plans/B06-4_CONV2/_v2_solution.json','w'),indent=1)
