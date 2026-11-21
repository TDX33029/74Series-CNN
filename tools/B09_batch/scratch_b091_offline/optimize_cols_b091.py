#!/usr/bin/env python3
"""DP 枚举 9 列(列大小 2/3/4,和32；4片列禁 PDIP-20)，按 ideal 连续分块最小化离散。"""
import json, re, collections
B='tools/B09_batch/data/B09-1_FC2_board.json'
d=json.load(open(B,encoding='utf-8'))
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
ny=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:ny[p['net']].append(p['y'])
ny={n:sum(v)/len(v) for n,v in ny.items()}
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4
U={}
for c in d['comps']:
    des=c['des']
    if not des.startswith('U'):continue
    L,W_=fpLW(c['fp'])
    jn=set(p['net'] for p in c['pins'] if p['net'] in ny)
    ideal=sum(ny[n] for n in jn)/len(jn) if jn else None
    U[des]=dict(ideal=ideal,L=L,nj=len(jn),pdip20='PDIP-20' in c['fp'],nonj=(not jn))
# 有 J 网络的按 ideal 排序；无 J 网络的作为自由项(放在 ideal=-2000 区)
withj=sorted([k for k in U if not U[k]['nonj']],key=lambda x:(-U[x]['ideal'],x))
freej=[k for k in U if U[k]['nonj']]
order=withj[:24]+freej+withj[24:]   # 自由项插入中部偏下
print('free(no J):',freej)
# DP: dp[pos][cols] = (cost, plan)
INF=float('inf')
dp=[[None]*10 for _ in range(33)]
dp[0][0]=(0.0,[])
for pos in range(33):
    for cols in range(9):
        cur=dp[pos][cols]
        if cur is None:continue
        for sz in (2,3,4):
            np_,nc=pos+sz,cols+1
            if np_>32 or nc>9:continue
            grp=order[pos:np_]
            if sz==4 and any(U[k]['pdip20'] for k in grp):continue
            # cost: 列内 ideal 相邻差之和(自由项 ideal 记 -2000)
            vals=[U[k]['ideal'] if U[k]['ideal'] is not None else -2000.0 for k in grp]
            # 自由项不参与偏差，用相邻有值项差近似；这里简单用极差
            cost=max(vals)-min(vals) if len(vals)>1 else 0.0
            tot=cur[0]+cost
            if dp[np_][nc] is None or tot<dp[np_][nc][0]:
                dp[np_][nc]=(tot,cur[1]+[list(grp)])
res=dp[32][9]
print('BEST cost=%.1f'%res[0])
for i,grp in enumerate(res[1]):
    vals=[U[k]['ideal'] for k in grp]
    print('C%d n=%d pdip=%d: %s'%(i+1,len(grp),sum(U[k]['pdip20'] for k in grp),' '.join(grp)))
json.dump(res[1],open('tools/B09_batch/scratch_b091_offline/best_cols.json','w'),indent=1)
