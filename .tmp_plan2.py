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

print('=== 方案 A：每组独占一块底板（12 块底板）===')
print('  跨板飞线 = 全部跨组信号 = 154 根（每根都要飞线）')
print()
print('  底板分配:')
tot_cost=0
for g in sorted(gcon,key=lambda x:-gcon[x]):
    print('    %-5s %2d 连接器'%(g,gcon[g]))
print('    合计 32 连接器 / 12 块底板')
print()
print('  问题: 154 根飞线全在底板之间，每块底板要和很多板连')
print()
print('=== 方案 B：按信号权重合并相邻组 ===')
cross_groups=set()
for (a,b) in pair: cross_groups|={a,b}
print('  参与跨组的组: %d 个'%len(cross_groups))
print()
# show each group's strongest partner
print('  每组最强伙伴:')
for g in sorted(gcon):
    partners=sorted(((w(g,o),o) for o in gcon if o!=g),reverse=True)
    top=partners[0] if partners else (0,'-')
    print('    %-5s -> %-5s (%d 信号)'%(g,top[1],top[0]))
