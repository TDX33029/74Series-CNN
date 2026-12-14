import json,random,math
S=json.load(open('.work_conn_20261213/plan/signal_nets_new.json',encoding='utf-8'))
P=json.load(open('.work_conn_20261213/plan/pads_new_layout.json',encoding='utf-8'))
POWER={'GND','+5V','+VLED'}
CONN=sorted([d for d in P if d.startswith('J')],key=lambda d:min(q['x'] for q in P[d]['pads']))
nets=[n for n in S if n not in POWER and len(S[n])>=2]
touch={n:{e['conn'] for e in S[n]} for n in nets}
def metrics(order):
    pos={c:i for i,c in enumerate(order)};tot=0;mx=0;cut=[0]*(len(order)-1)
    for n in nets:
        idx=[pos[c] for c in touch[n]];lo,hi=min(idx),max(idx)
        tot+=hi-lo;mx=max(mx,hi-lo)
        for k in range(lo,hi):cut[k]+=1
    return tot,max(cut),mx,cut
REF="J20411 J20407 J20408 J20409 J20410 J20406 J20405 J20404 J20401 J20402 J20403 J20101 J21002 J21001 J21101 J20001 J21102 J20204 J20206 J20208 J20205 J20201 J20202 J20203 J20207 J21103".split()
MINE=json.load(open('.work_subA_v41/order_best2.json',encoding='utf-8'))['order']
cap=69
def polish(order,cap):
    best=list(order);m=metrics(best)
    improved=True
    while improved:
        improved=False
        # 2-opt (swap)
        for i in range(len(best)):
            for j in range(i+1,len(best)):
                a=list(best);a[i],a[j]=a[j],a[i]
                mm=metrics(a)
                if mm[1]<=cap and (mm[1],mm[0])<(m[1],m[0]):best,m=a,mm;improved=True
        # insertion
        for i in range(len(best)):
            for j in range(len(best)):
                if i==j:continue
                a=list(best);x=a.pop(i);a.insert(j,x)
                mm=metrics(a)
                if mm[1]<=cap and (mm[1],mm[0])<(m[1],m[0]):best,m=a,mm;improved=True
    return best,m
cands={}
for name,start in [('ref',REF),('mine',MINE)]:
    b,m=polish(start,cap)
    print(name,'start',metrics(start)[:3],'-> polished',m[:3])
    cands[name]=(b,m)
# SA with cap from both, then polish
def sa(seed,start,iters):
    random.seed(seed);best=list(start);bs=metrics(best);cs=bs
    for it in range(iters):
        temp=max(0.3,40.0*(1-it/iters))
        a=list(best);r=random.random()
        if r<0.5:
            i,j=random.sample(range(26),2);a[i],a[j]=a[j],a[i]
        else:
            i,j=random.sample(range(26),2);x=a.pop(i);a.insert(j,x)
        mm=metrics(a)
        if mm[1]>cap:continue
        d=mm[0]-cs[0]
        if d<0 or random.random()<math.exp(-d/temp):cs=mm
        if (mm[1],mm[0])<(bs[1],bs[0]):best,bs=a,mm
    return best,bs
for seed in range(4):
    for name,start in [('ref',REF),('mine',MINE)]:
        b,m=sa(seed*7+len(name),start,30000)
        b2,m2=polish(b,cap)
        if (m2[1],m2[0])<(cands[name][1][1],cands[name][1][0]):cands[name]=(b2,m2)
        print('sa seed %d %s -> %s'%(seed,name,m2[:3]))
best=None
for name,(b,m) in cands.items():
    print(name,'final',m[:3],' '.join(b))
    if best is None or (m[1],m[0])<(best[1][1],best[1][0]):best=(b,m)
print('BEST',best[1][:3])
print(' '.join(best[0]))
json.dump({'order':best[0],'crossings':best[1][0],'maxSeam':best[1][1],'maxSpan':best[1][2],'cut':best[1][3]},
          open('.work_subA_v41/order_final.json','w'),ensure_ascii=False)
