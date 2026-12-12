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

gcon={'B01':1,'B02':1,'B03':8,'B04R':11,'B05':1,'B06':1,'B07':1,
      'B08':1,'B09':1,'B10':1,'B11':2,'B12':3}

print('=== 按连接器数排序的组 ===')
for g,n in sorted(gcon.items(),key=lambda x:-x[1]):
    print('  %-5s %2d 个 64P'%(g,n))
print()
print('=== 组间信号权重（用于决定同板）===')
w=[]
for (a,b),s in pair.items():
    w.append((len(s),a,b))
w.sort(reverse=True)
for n,a,b in w[:25]:
    print('  %-5s <-> %-5s : %3d 信号'%(a,b,n))
