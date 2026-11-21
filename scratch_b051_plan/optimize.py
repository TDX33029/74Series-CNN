#!/usr/bin/env python3
"""B05-1_POOL1 布局优化：模拟退火 + 局部搜索，列内按理想y排序，硬约束本体gap>=4mil+焊盘边界"""
import json,re,math,random,collections,copy
BOARD=r'D:\Document\tempPrj\74Series-CNN\tools\B05_batch\data\B05-1_POOL1_board.json'
OUT=r'D:\Document\tempPrj\74Series-CNN\tools\B05_batch\plans\B05-1_POOL1\layout.json'
d=json.load(open(BOARD,encoding='utf-8'))
comps=d['comps']
X0,Y1,W,H=[float(v) for v in next(o['polygon'] for o in d['outline'] if o['layer']==11 and o['polygon'][0]=='R')[1:5]]
Y0=Y1-H; EDGE=13.5   # 留1.7mil安全余量(strict_check用11.8)

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pr(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

chips=[]
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in comps if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
for c in comps:
    if not c['des'].startswith('U'):continue
    L,_=fpLW(c['fp'])
    hp=max(abs(p['y']-c['y'])+pr(p) for p in c['pins'])
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else c['y']
    chips.append(dict(des=c['des'],x=c['x'],y=c['y'],L=L,hp=hp,ideal=ideal,
                      nconn=len(jn),rot=c['rot'],layer=c['layer']))
N=len(chips)
XCOLS=sorted(set(round(c['x'],1) for c in chips))
GMIN=4.0; GTGT=11.0

def ordercol(ids):
    return sorted(ids,key=lambda i:-chips[i]['ideal'])

def over(i):
    """焊盘沿y超出本体的量(正=焊盘更长)"""
    return chips[i]['hp']-chips[i]['L']/2

def eval_col(ids):
    if not ids: return True,{},[],0,0
    order=ordercol(ids)
    top=chips[order[0]];bot=chips[order[-1]]
    maxspan=(-EDGE-top['hp'])-(Y0+EDGE+bot['hp'])
    pairs=list(zip(order,order[1:]))
    halfsum=sum((chips[a]['L']+chips[b]['L'])/2 for a,b in pairs)
    # 每对最小本体间隙 = max(4, 6.5+over_a+over_b)，保证焊盘真实间隙>=6.5mil
    gmins=[max(GMIN,6.5+over(a)+over(b)) for a,b in pairs]
    ng=len(order)-1
    slack=maxspan-halfsum-sum(gmins)
    if slack < -1e-6: return False,{},[],slack,maxspan
    gaps=[min(max(GTGT,g),g+slack/ng if ng else g) for g in gmins]
    pos={order[0]:-EDGE-top['hp']}
    for k,(a,b) in enumerate(pairs):
        pos[b]=pos[a]-(chips[a]['L']+chips[b]['L'])/2-gaps[k]
    realgaps=[pos[a]-pos[b]-(chips[a]['L']+chips[b]['L'])/2 for a,b in pairs]
    leftover=maxspan-halfsum-sum(realgaps)
    if leftover>1e-6:
        diffs=sorted(pos[i]-chips[i]['ideal'] for i in order)
        med=diffs[len(diffs)//2]
        delta=min(max(med,0),leftover)
        for i in order: pos[i]-=delta
    return True,pos,realgaps,slack,maxspan

def eval_state(state):
    cost=0.0;info={}
    for ci,ids in enumerate(state):
        ok,pos,gaps,slack,maxspan=eval_col(ids)
        info[ci]=(ok,pos,gaps,slack,maxspan)
        if not ok:
            cost+=1e6+abs(slack)*200;continue
        for g in gaps: cost+=max(0.0,8.0-g)*25
        for i in ids:
            y=pos[i];c=chips[i]
            cost+=abs(y-c['ideal'])*0.03
            cost+=abs(XCOLS[ci]-c['x'])/100*1.5
            cost+=abs(y-c['y'])/100*0.25
            cost-=c['nconn']*(9-ci)*0.9
    return cost,info

state=[[] for _ in XCOLS]
for i,c in enumerate(chips):
    ci=min(range(len(XCOLS)),key=lambda k:abs(XCOLS[k]-c['x']))
    state[ci].append(i)
cur,info=eval_state(state)
best=copy.deepcopy(state);bestcost=cur
print('init cost',round(cur,1),'best',round(bestcost,1),flush=True)
random.seed(20261121)
T0=12.0;Tend=0.02;ITERS=260000
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    a=random.randrange(len(state));b=random.randrange(len(state))
    if a==b or not state[a] or not state[b]:continue
    ia=random.randrange(len(state[a]));ib=random.randrange(len(state[b]))
    state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
    c2,_=eval_state(state)
    if c2<=cur or random.random()<math.exp(-(c2-cur)/max(T,1e-6)):
        cur=c2
        if c2<bestcost:bestcost=c2;best=copy.deepcopy(state)
    else:
        state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
print('SA best',round(bestcost,1),flush=True)
# 局部穷举交换改进
state=copy.deepcopy(best);cur=bestcost
improved=True
while improved:
    improved=False
    for a in range(len(state)):
        for b in range(a+1,len(state)):
            for ia in range(len(state[a])):
                for ib in range(len(state[b])):
                    state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
                    c2,_=eval_state(state)
                    if c2<cur-1e-6:
                        cur=c2;improved=True
                    else:
                        state[a][ia],state[b][ib]=state[b][ib],state[a][ia]
    print('local pass cost',round(cur,1),flush=True)
best=state;bestcost=cur
cost,info=eval_state(best,detailed=False) if False else eval_state(best)
_,info=eval_state(best)
layout={}
print('\n=== FINAL cost',round(cost,1),'===')
for ci,ids in enumerate(best):
    ok,pos,gaps,slack,maxspan=info[ci]
    print(f'col x={XCOLS[ci]:8.1f} n={len(ids)} ok={ok} slack={slack:7.1f} gaps='+','.join(f'{g:.1f}' for g in gaps))
    if not ok:
        print('  INFEASIBLE',[chips[i]['des'] for i in ids]);continue
    for i in ordercol(ids):
        c=chips[i]
        print(f"  {c['des']:8s} y={pos[i]:9.2f} ideal={c['ideal']:8.0f} dx={XCOLS[ci]-c['x']:7.1f} dy={pos[i]-c['y']:8.1f} conn={c['nconn']}")
        layout[c['des']]=dict(x=XCOLS[ci],y=round(pos[i],2),rot=c['rot'],layer=c['layer'])
print('entries',len(layout))
import os
os.makedirs(os.path.dirname(OUT),exist_ok=True)
json.dump(layout,open(OUT,'w',encoding='utf-8'),indent=1)
print('wrote',OUT)
