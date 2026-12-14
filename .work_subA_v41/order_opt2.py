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
def sa_maxseam(seed,iters):
    random.seed(seed);best=list(CONN);bs=metrics(best);cs=bs
    for it in range(iters):
        temp=max(0.3,4.0*(1-it/iters))
        a=list(best);r=random.random()
        if r<0.45:
            i,j=random.sample(range(26),2);a[i],a[j]=a[j],a[i]
        elif r<0.9:
            i,j=random.sample(range(26),2);x=a.pop(i);a.insert(j,x)
        else:
            i,j=random.sample(range(26),2)
            if i>j:i,j=j,i
            seg=a[i:j];random.shuffle(seg);a[i:j]=seg
        m=metrics(a)
        d=(m[1]-cs[1])*1000+(m[0]-cs[0])
        if d<0 or random.random()<math.exp(-d/(temp*1000)):
            cs=m
            if (m[1],m[0])<(bs[1],bs[0]):best,bs=a,m
    return best,bs
best=None
for seed in range(8):
    b,bs=sa_maxseam(seed,60000)
    print('A seed %d maxSeam %d crossings %d'%(seed,bs[1],bs[0]),flush=True)
    if best is None or (bs[1],bs[0])<(best[1][1],best[1][0]):best=(b,bs)
order,bs=best
m=bs[1]
print('phase A best maxSeam %d crossings %d'%(m,bs[0]),flush=True)
# phase B: minimise crossings with maxSeam<=m
def sa_cross(seed,iters,cap):
    random.seed(seed);best=list(order);bs=metrics(best);cs=bs
    for it in range(iters):
        temp=max(0.3,60.0*(1-it/iters))
        a=list(best);r=random.random()
        if r<0.45:
            i,j=random.sample(range(26),2);a[i],a[j]=a[j],a[i]
        elif r<0.9:
            i,j=random.sample(range(26),2);x=a.pop(i);a.insert(j,x)
        else:
            i,j=random.sample(range(26),2)
            if i>j:i,j=j,i
            seg=a[i:j];random.shuffle(seg);a[i:j]=seg
        mm=metrics(a)
        if mm[1]>cap:continue
        d=mm[0]-cs[0]
        if d<0 or random.random()<math.exp(-d/temp):cs=mm
        if (mm[1],mm[0])<(bs[1],bs[0]):best,bs=a,mm
    return best,bs
for seed in range(6):
    b,bs2=sa_cross(seed,80000,m)
    print('B seed %d maxSeam %d crossings %d maxSpan %d'%(seed,bs2[1],bs2[0],bs2[2]),flush=True)
    if bs2<(bs[1],bs[0]):order,bs=b,bs2
t,ms,mx,cut=metrics(order)
print('FINAL maxSeam %d crossings %d maxSpan %d'%(ms,t,mx))
print('order:',' '.join(order));print('cut:',cut)
json.dump({'order':order,'crossings':t,'maxSeam':ms,'maxSpan':mx},open('.work_subA_v41/order_best2.json','w'),ensure_ascii=False)
