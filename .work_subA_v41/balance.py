import sys; sys.path.insert(0,'.work_subA_v41')
from lib import *
random.seed(7)
color=dsatur()
cur,info,U,REQ=eval_color(color)
print('start',cur,info)
best=dict(color); bestpen=cur
for it in range(30000):
    L=random.randrange(6)
    ks=[k for k in keys if color[k]==L]
    if not ks: continue
    k=random.choice(ks)
    L2=random.randrange(6)
    if L2==L: continue
    if any(color[n]==L2 for n in adj[k]): continue
    old=color[k]; color[k]=L2
    p,_,_,_=eval_color(color)
    if p<cur-1e-9:
        cur=p
        if p<bestpen: bestpen=p; best=dict(color)
    else: color[k]=old
    if it%5000==0: print(it,round(cur,1),round(bestpen,1))
color=best
p,info,U,REQ=eval_color(color)
print('final',p)
print('counts',sorted(collections.Counter(color.values()).items()))
for L,i in enumerate(info): print('L',L,'nets/load/maxlane',i)
json.dump(color,open('.work_subA_v41/color.json','w'))
