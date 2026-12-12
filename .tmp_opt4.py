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
# how many signals does B04R have with everyone else?
print('=== B04R 与其它组的全部连接 ===')
tot=0
for o in gcon:
    if o=='B04R': continue
    n=w('B04R',o); tot+=n
    print('  B04R <-> %-5s : %2d'%(o,n))
print('  合计 %d'%tot)
print()
print('=== 其余 11 组互相之间的连接 ===')
tot2=0
for a,b in itertools.combinations([g for g in gcon if g!='B04R'],2):
    n=w(a,b)
    if n: tot2+=n
print('  合计 %d'%tot2)
print()
print('→ B04R 一个组贡献 %d 根飞线，占全部 %d 的 %.0f%%'%(tot,tot+tot2,100*tot/(tot+tot2)))
