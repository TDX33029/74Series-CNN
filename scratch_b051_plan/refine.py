#!/usr/bin/env python3
"""在严格可行解上做局部交换，精确评估 wire_span / pin_deviation，优先降低走线跨度"""
import json,re,math,collections,copy,os
ROOT=r'D:\Document\tempPrj\74Series-CNN'
BOARD=ROOT+r'\tools\B05_batch\data\B05-1_POOL1_board.json'
LAYOUT=ROOT+r'\tools\B05_batch\plans\B05-1_POOL1\layout.json'
d=json.load(open(BOARD,encoding='utf-8'))
layout=json.load(open(LAYOUT,encoding='utf-8'))
comps=d['comps']
X0,Y1,W,H=[float(v) for v in next(o['polygon'] for o in d['outline'] if o['layer']==11 and o['polygon'][0]=='R')[1:5]]
Y0=Y1-H; EDGE=13.5

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pr(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in comps if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}

# 每片 U 的数据 + 焊盘相对偏移
U={}
for c in comps:
    if not c['des'].startswith('U'):continue
    L,_=fpLW(c['fp'])
    hp=max(abs(p['y']-c['y'])+pr(p) for p in c['pins'])
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else c['y']
    pads=[(p['net'] or '',p['x']-c['x'],p['y']-c['y']) for p in c['pins']]
    U[c['des']]=dict(x=c['x'],y=c['y'],L=L,hp=hp,ideal=ideal,nconn=len(jn),pads=pads)
deslist=sorted(U)

# 固定器件焊盘(绝对坐标)
fixed_pts=[]
for c in comps:
    if c['des'].startswith('U'):continue
    for p in c['pins']:
        fixed_pts.append((p['net'] or '',p['x'],p['y']))
XCOLS=sorted(set(round(U[dd]['x'],1) for dd in deslist))
NCOL=len(XCOLS)

def make_state(lay):
    st=[[] for _ in XCOLS]
    for dd in deslist:
        ci=min(range(NCOL),key=lambda k:abs(XCOLS[k]-lay[dd]['x']))
        st[ci].append(dd)
    return st

def ordercol(ids):return sorted(ids,key=lambda dd:-U[dd]['ideal'])

def eval_col(ids):
    if not ids:return True,{},[]
    order=ordercol(ids)
    top=U[order[0]];bot=U[order[-1]]
    maxspan=(-EDGE-top['hp'])-(Y0+EDGE+bot['hp'])
    pairs=list(zip(order,order[1:]))
    halfsum=sum((U[a]['L']+U[b]['L'])/2 for a,b in pairs)
    over=lambda dd:U[dd]['hp']-U[dd]['L']/2
    gmins=[max(4.0,6.5+over(a)+over(b)) for a,b in pairs]
    ng=len(pairs);slack=maxspan-halfsum-sum(gmins)
    if slack<-1e-6:return False,{},[]
    gaps=[min(max(11.0,g),g+slack/ng if ng else g) for g in gmins]
    pos={order[0]:-EDGE-top['hp']}
    for k,(a,b) in enumerate(pairs):
        pos[b]=pos[a]-(U[a]['L']+U[b]['L'])/2-gaps[k]
    leftover=maxspan-halfsum-sum(gaps)
    if leftover>1e-6:
        diffs=sorted(pos[i]-U[i]['ideal'] for i in order)
        med=diffs[len(diffs)//2]
        delta=min(max(med,0),leftover)
        for i in order:pos[i]-=delta
    realgaps=[pos[a]-pos[b]-(U[a]['L']+U[b]['L'])/2 for a,b in pairs]
    return True,pos,realgaps

def metrics(state):
    pos={};okall=True;allg=[]
    for ci,ids in enumerate(state):
        ok,p,g=eval_col(ids)
        if not ok:return None
        pos.update(p);allg+=g
    # wire span
    net_pts=collections.defaultdict(list)
    for net,x,y in fixed_pts:
        if net.upper() not in SKIP:net_pts[net].append((x,y))
    for dd,py in pos.items():
        cx=XCOLS[min(range(NCOL),key=lambda k:any(state[k].count(dd) for _ in [0]) )] if False else None
        # 找到 dd 的列
        cx=next(XCOLS[k] for k in range(NCOL) if dd in state[k])
        for net,dx,dy in U[dd]['pads']:
            if net.upper() not in SKIP:net_pts[net].append((cx+dx,py+dy))
    ws=0.0
    for net,pts in net_pts.items():
        if len(pts)<2:continue
        xs=[p[0] for p in pts];ys=[p[1] for p in pts]
        ws+=max(xs)-min(xs)+max(ys)-min(ys)
    pin=sum(abs(pos[dd]-U[dd]['ideal']) for dd in deslist if U[dd]['nconn'])
    mind=min(allg) if allg else 999
    return dict(ws=ws,pin=pin,minGap=mind,pos=pos,allg=allg)

state=make_state(layout)
m=metrics(state)
print('start',round(m['ws']),round(m['pin']),'minGap',round(m['minGap'],2),flush=True)
best=copy.deepcopy(state);bestm=m
# 目标: 主降 ws, 但 pin 不得显著恶化(<=12500), minGap>=4
def score(mm):
    if mm is None:return 1e12
    pen=0
    if mm['pin']>12300:pen+=(mm['pin']-12300)*2
    if mm['minGap']<4:pen+=1e6
    return mm['ws']+pen

cur=score(m)
for it in range(60):
    improved=False
    for a in range(NCOL):
        for b in range(a+1,NCOL):
            for ia in range(len(state[a])):
                for ib in range(len(state[b])):
                    state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
                    mm=metrics(state)
                    sc=score(mm)
                    if sc<cur-1e-6:
                        cur=sc;improved=True
                    else:
                        state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
    mm=metrics(state)
    print('pass',it,'ws',round(mm['ws']),'pin',round(mm['pin']),'minGap',round(mm['minGap'],2),flush=True)
    if not improved:break
best=state;bestm=metrics(best)
print('FINAL ws',round(bestm['ws']),'pin',round(bestm['pin']),'minGap',round(bestm['minGap'],2))
for ci in range(NCOL):
    ids=ordercol(best[ci]);ok,pos,g=eval_col(best[ci])
    print(f"col {XCOLS[ci]:.1f} gaps "+','.join(f'{x:.1f}' for x in g)+' : '+', '.join(f'{dd}@{pos[dd]:.0f}' for dd in ids))
newlay={}
for ci in range(NCOL):
    ok,pos,g=eval_col(best[ci])
    for dd in best[ci]:
        cx=XCOLS[ci]
        newlay[dd]=dict(x=cx,y=round(pos[dd],2),rot=layout[dd]['rot'],layer=layout[dd]['layer'])
json.dump(newlay,open(LAYOUT,'w',encoding='utf-8'),indent=1)
print('wrote',LAYOUT)
