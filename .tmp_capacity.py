import json,collections,re,itertools
d=json.load(open('Simulation5/reports/CONN64_MAP_20261211.json',encoding='utf-8'))
sig=d['signals']; conns=d['connectors']

def group(board):
    for pat,g in [(r'^B01_','B01'),(r'^B02_','B02'),(r'^B03-\d','B03'),
        (r'^B04R_','B04R'),(r'^B05[AR]_','B05'),(r'^B06[AR]_','B06'),
        (r'^B07[AR]_','B07'),(r'^B08[AR]_','B08'),(r'^B09[AR]_','B09'),
        (r'^B10[AR]_','B10'),(r'^B11-','B11'),(r'^B12-','B12'),(r'^B13','B13')]:
        if re.match(pat,board): return g
    return board

# how many 64P connectors does each group have?
gconn=collections.defaultdict(list)
for key in conns:
    board,ref=key.split('|')
    gconn[group(board)].append((board,ref))
print('=== 每组的 64P 连接器数 ===')
for g,l in sorted(gconn.items()): print('  %-5s %d 个: %s'%(g,len(l),[x[1] for x in l]))

print()
print('=== 每组连接器的信号引脚用量 ===')
gpins=collections.Counter()
for name,locs in sig.items():
    for x in locs: gpins[(group(x['board']),x['conn'])]+=1
for (g,c),n in sorted(gpins.items()): print('  %-5s %-8s %2d/64 引脚'%(g,c,n))

print()
print('=== 关键：组间信号需要多少根底板走线 ===')
pair=collections.defaultdict(set)
for name,locs in sig.items():
    gs={group(x['board']) for x in locs}
    if len(gs)<2: continue
    for a,b in itertools.combinations(sorted(gs),2): pair[(a,b)].add(name)
# if two groups sit on same backplane, their shared signals can be routed directly
# count total unique signal names that cross group boundary
cross=set()
for (a,b),s in pair.items(): cross|=s
print('  跨组唯一信号名: %d'%len(cross))
print('  单组内部信号（不需底板）: %d'%(len(sig)-len(cross)))
