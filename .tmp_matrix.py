import json,collections,re,itertools
d=json.load(open('Simulation5/reports/CONN64_MAP_20261211.json',encoding='utf-8'))
sig=d['signals']
def group(board):
    """Map board -> composite group key."""
    b=board
    for pat,g in [
        (r'^B01_',  'B01'), (r'^B02_', 'B02'), (r'^B03-\d', 'B03'),
        (r'^B04R_', 'B04R'), (r'^B04A_','B04A'),
        (r'^B05[AR]_','B05'), (r'^B06[AR]_','B06'),
        (r'^B07[AR]_','B07'), (r'^B08[AR]_','B08'),
        (r'^B09[AR]_','B09'), (r'^B10[AR]_','B10'),
        (r'^B11-', 'B11'), (r'^B12-','B12'), (r'^B13','B13'),
    ]:
        if re.match(pat,b): return g
    return b

# group-pair -> set of signals
pair=collections.defaultdict(set)
for name,locs in sig.items():
    groups={group(x['board']) for x in locs}
    if len(groups)<2: continue
    for a,b in itertools.combinations(sorted(groups),2):
        pair[(a,b)].add(name)

print('=== 组间通信矩阵（信号数）===')
tot=0
for (a,b),s in sorted(pair.items(),key=lambda x:-len(x[1])):
    print('  %-5s <-> %-5s : %3d 信号'%(a,b,len(s)))
    tot+=len(s)
print()
print('组对总数:',len(pair),' 信号边总数:',tot)
print()
print('=== 每个组的对外信号数 ===')
deg=collections.Counter()
for (a,b),s in pair.items():
    deg[a]+=len(s); deg[b]+=len(s)
for g,n in deg.most_common(): print('  %-5s : %3d'%(g,n))
