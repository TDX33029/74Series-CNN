import json,collections,re,itertools,sys
d=json.load(open('Simulation5/reports/CONN64_MAP_20261211.json',encoding='utf-8'))
sig=d['signals']
def group(board):
    for pat,g in [(r'^B01_','B01'),(r'^B02_','B02'),(r'^B03-\d','B03'),
        (r'^B04R_','B04R'),(r'^B05[AR]_','B05'),(r'^B06[AR]_','B06'),
        (r'^B07[AR]_','B07'),(r'^B08[AR]_','B08'),(r'^B09[AR]_','B09'),
        (r'^B10[AR]_','B10'),(r'^B11-','B11'),(r'^B12-','B12'),(r'^B13','B13')]:
        if re.match(pat,board): return g
    return board
pair=collections.defaultdict(set)
for name,locs in sig.items():
    gs={group(x['board']) for x in locs}
    if len(gs)<2: continue
    for a,b in itertools.combinations(sorted(gs),2): pair[(a,b)].add(name)
def w(a,b): return len(pair.get((a,b),pair.get((b,a),set())))
gcon={'B01':1,'B02':1,'B03':8,'B04R':11,'B05':1,'B06':1,'B07':1,
      'B08':1,'B09':1,'B10':1,'B11':2,'B12':3}
groups=list(gcon)
TOTAL=sum(w(a,b) for a,b in itertools.combinations(groups,2))
print('全部跨组信号总量:',TOTAL)
print()

def set_partitions(lst):
    if not lst: yield []; return
    f,r=lst[0],lst[1:]
    for p in set_partitions(r):
        for i in range(len(p)): yield p[:i]+[[f]+p[i]]+p[i+1:]
        yield [[f]]+p

CAP=12
best=None
n=0
for p in set_partitions(groups):
    n+=1
    sizes=[sum(gcon[g] for g in b) for b in p]
    if max(sizes)>CAP: continue
    cost=0
    for i in range(len(p)):
        for j in range(i+1,len(p)):
            for a in p[i]:
                for b in p[j]: cost+=w(a,b)
    key=(len(p),cost)
    if best is None or key<best[0]: best=(key,p,sizes)
print('穷举分区数:',n)
(k1,cost),p,sizes=best
print()
print('=== 最优（先最少底板，再最少飞线）===')
print('  %d 块底板, 跨板飞线 %d 根 (占总量 %.0f%%)'%(len(p),cost,100*cost/TOTAL))
for b,sz in zip(p,sizes): print('    %2d 连接器: %s'%(sz,b))
