#!/usr/bin/env python3
"""枚举 8 列(4,4,4,3,4,4,4,4) 可行划分; 检查几何硬约束是否可满足。"""
import json,re,itertools,sys
from collections import defaultdict

b=json.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
cm={c['des']:c for c in b['comps']}
Us=[c for c in b['comps'] if c['des'].startswith('U')]
def prad(p):
 pa=p.get('pad') or []; return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
def hy(c): return max(abs(float(p['x'])-float(c['x']))+prad(p) for p in c['pins'])
def L(c):
 m=re.search(r'L([\d.]+)-W',c['fp']); return float(m.group(1))*1000/25.4
info={c['des']:(L(c),hy(c)) for c in Us}
dids=sorted(info)
Y0=-3228.3465; EDGE=11.8; H=3228.3465

def feasible(sub,gap):
    # 任意顺序都可调整; 求是否存在一个顺序使 pad 全在板内且体间隙>=gap
    best=None
    for perm in itertools.permutations(sub):
        ys=[0.0]
        for i in range(1,len(perm)):
            ys.append(ys[-1]-(info[perm[i-1]][0]+info[perm[i]][0])/2-gap)
        top=-EDGE-info[perm[0]][1]
        bot=Y0+EDGE+info[perm[-1]][1]
        if top-bot >= ys[0]-ys[-1]-1e-6:
            return perm
    return None

for gap in [11,8,6,4,2,1,0.5,0.1]:
    feas4=set(); feas3=set()
    for sub in itertools.combinations(dids,4):
        if feasible(sub,gap): feas4.add(frozenset(sub))
    for sub in itertools.combinations(dids,3):
        if feasible(sub,gap): feas3.add(frozenset(sub))
    nb=sum(1 for f in feas4 if any(info[d][0]>900 for d in f))
    print(f'gap={gap}: feasible4={len(feas4)} feasible3={len(feas3)} 4-sets-with-big={nb}')
    # 精确覆盖: 7个4子集 + 1个3子集 (暴力回溯)
    allset=set(dids)
    sol=[None]
    def bt(rem,k4,k3,acc):
        if sol[0]: return
        if k4==0 and k3==0:
            if not rem: sol[0]=list(acc)
            return
        if k4>0:
            cand=[f for f in feas4 if f<=rem]
            # 优先选含 big 的
            cand.sort(key=lambda f:-sum(1 for d in f if info[d][0]>900))
            for f in cand:
                bt(rem-set(f),k4-1,k3,acc+[tuple(sorted(f))])
                if sol[0]: return
        else:
            for f in feas3:
                if f<=rem:
                    bt(rem-set(f),k4,k3-1,acc+[tuple(sorted(f))])
                    if sol[0]: return
    bt(frozenset(allset),7,1,[])
    print('  exact cover:', 'FOUND' if sol[0] else 'NONE')
    if sol[0]:
        for s in sol[0]: print('   ',s)
        break
