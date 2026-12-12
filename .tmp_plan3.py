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

CAP=12
print('=== 关键：B03(8个) 能和谁同板？上限 %d ==='%CAP)
print()
cands=[g for g in gcon if g!='B03']
for r in range(1,4):
    for combo in itertools.combinations(cands,r):
        sz=8+sum(gcon[g] for g in combo)
        if sz>CAP: continue
        # saved = signals between B03 and these groups (turned into on-board)
        saved=sum(w('B03',g) for g in combo)
        print('  B03 + %-28s = %2d 连接器, 消除飞线 %3d'%(str(combo),sz,saved))
print()
print('=== 同理：B04R(11个) 能和谁同板？ ===')
for combo in itertools.combinations([g for g in gcon if g!='B04R'],1):
    sz=11+gcon[combo[0]]
    if sz<=CAP:
        print('  B04R + %-10s = %2d 连接器, 消除飞线 %3d'%(combo[0],sz,w('B04R',combo[0])))
