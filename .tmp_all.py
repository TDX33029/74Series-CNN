import json,collections,re,itertools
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

def partitions(lst, k):
    """all set partitions of lst into exactly k non-empty blocks"""
    if k==1: yield [lst]; return
    if len(lst)<k: return
    first=lst[0]; rest=lst[1:]
    for p in partitions(rest,k-1):
        yield [[first]]+p
    for p in partitions(rest,k):
        for i in range(len(p)):
            yield p[:i]+[[first]+p[i]]+p[i+1:]

for CAP in (12,10,9,8,7):
    print('===== 每底板 %d 个连接器 ====='%CAP)
    best=None
    for k in range(2,7):
        for p in partitions(groups,k):
            sizes=[sum(gcon[g] for g in blk) for blk in p]
            if max(sizes)>CAP: continue
            # cost: sum of cross-board signal weights
            cost=0
            for i in range(len(p)):
                for j in range(i+1,len(p)):
                    for a in p[i]:
                        for b in p[j]: cost+=w(a,b)
            if best is None or cost<best[0]:
                best=(cost,p,sizes)
        if best: break
    if best:
        c,p,sizes=best
        print('  %d 块底板, 跨板信号 %d'%(len(p),c))
        for blk,sz in zip(p,sizes):
            print('     %2d连接器: %s'%(sz,blk))
    else:
        print('  无解')
    print()
