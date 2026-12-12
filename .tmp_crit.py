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

print('=== 关键问题1：B04R 的 11 个 J1 是同一块板的 11 个连接器吗？===')
c=collections.defaultdict(list)
for k in d['connectors']:
    b,r=k.split('|'); c[b].append(r)
for b in sorted(c):
    if len(c[b])>1: print('  %-18s %s'%(b,c[b]))
print()
print('  B04R_CONV1-1..11 各 1 个 J1 = 11 个独立板，每板 1 个 64P')
print()

print('=== 关键问题2：B04R 每板只有 1 个 64P，但组内 11 板怎么互联？===')
print('  答案：J1~J4 那 160 个 60P SMD 叠层连接器')
print()

print('=== 关键问题3：如果 B05-B10 组内 J1-J4 不做走线（你说的），会怎样？===')
# B05-B10 each group: how many signals are strictly intra-group?
for g in ['B05','B06','B07','B08','B09','B10']:
    intra=set(); cross=set()
    for name,locs in sig.items():
        gs={group(x['board']) for x in locs}
        if g in gs:
            if len(gs)==1: intra.add(name)
            else: cross.add(name)
    print('  %-5s 组内信号 %3d, 跨组信号 %3d'%(g,len(intra),len(cross)))
