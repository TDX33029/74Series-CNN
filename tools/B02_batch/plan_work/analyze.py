#!/usr/bin/env python3
"""离线分析 B02_TIMING board.json：提取U几何、列分布、连接、固定对象基线。"""
import json, sys, re, collections, math

BOARD = 'tools/B02_batch/data/B02_TIMING_board.json'
d = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in d['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def pad_ext(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return (max(max(xs),-min(xs)), max(max(ys),-min(ys)))

chips = sorted([c for c in d['comps'] if c['des'].startswith('U')], key=lambda c:c['x'])
# 排针 net -> y 均值（原符号，负y）
j = next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
print('=== 排针信号网络数:',len(net_y),' 网络均y范围:', round(min(net_y.values())), round(max(net_y.values())))

# 芯片间连接权重
net2u=collections.defaultdict(set)
for c in chips:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(c['des'])
uw=collections.Counter()
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):
            uw[(us[i],us[k])]+=1

print('\n=== 每片U几何 ===')
info={}
for c in chips:
    des=c['des']; L,W=fpLW(c['fp']); ph,pv=pad_ext(c)
    rot=abs(c.get('rot',0))%180
    body_y = L if rot==90 else W   # 本体沿y方向长度
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in ns)/len(ns) if ns else None
    info[des]=dict(x=c['x'],y=c['y'],rot=c['rot'],layer=c['layer'],L=L,W=W,
                   body_y=body_y,ph=ph,pv=pv,npins=len(c['pins']),njn=len(ns),ideal=ideal)
    print(f"{des} x={c['x']:6.0f} y={c['y']:7.0f} rot={c['rot']:3.0f} L={L:6.1f} W={W:6.1f} "
          f"body_y={body_y:6.1f} padHW={ph:6.1f} padVH={pv:6.1f} pins={len(c['pins']):2d} "
          f"jn={len(ns):2d} ideal={ideal if ideal is None else round(ideal)}")

print('\n=== 列分布(按x聚类) ===')
cols=collections.defaultdict(list)
for c in chips: cols[round(c['x'])].append(c['des'])
for x in sorted(cols):
    print(f"x={x}: {sorted(cols[x],key=lambda d:comps[d]['y'])}")

print('\n=== 原板本体重叠(strict判据:同层,>4mil^2) ===')
bmap={}
for des,ii in info.items():
    w = ii['W'] if ii['rot']%180==90 else ii['L']
    h = ii['body_y']
    bmap[des]=(ii['x']-w/2,ii['y']-h/2,ii['x']+w/2,ii['y']+h/2,ii['layer'])
ds=sorted(bmap)
ovs=[]
for i in range(len(ds)):
    for k in range(i+1,len(ds)):
        a,b=bmap[ds[i]],bmap[ds[k]]
        if a[4]!=b[4]:continue
        ox=min(a[2],b[2])-max(a[0],b[0]);oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4:
            ovs.append((ds[i],ds[k],round(ox*oy)))
for a,b,ar in ovs:print(f"  {a}<->{b} 面积={ar}")

print('\n=== 强连接对(n>=2) ===')
for (a,b),n in sorted(uw.items(), key=lambda kv:-kv[1])[:20]:
    print(f"  {a}<->{b} n={n}")

print('\n=== 固定对象基线校验值 ===')
fixed={}
for des in sorted(comps):
    if des.startswith('U'):continue
    c=comps[des]
    fixed[des]=(round(c['x'],2),round(c['y'],2),round(c['rot'],2),c['layer'])
for des in sorted(fixed):print(f"  {des}: {fixed[des]}")

json.dump(info, open('tools/B02_batch/plan_work/uinfo.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('\n写出 uinfo.json')
