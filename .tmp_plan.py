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

# PCB count per group
gpcb={'B01':1,'B02':1,'B03':8,'B04R':11,'B05':4,'B06':10,'B07':4,
      'B08':12,'B09':12,'B10':4,'B11':2,'B12':3,'B13':1}
print('=== 各组的 PCB 数量 ===')
for g,n in sorted(gpcb.items()): print('  %-5s %2d 块板'%(g,n))
print('  总计 %d 块板（B13 独立不算）'%sum(v for k,v in gpcb.items() if k!='B13'))

print()
print('=== 方案：把组打成 100x100mm 底板 ===')
# connector is 82mm tall -> only 1 row. width 5.2mm each + gap
# a module = stack of boards sharing one 64P row on the backplane
print('  连接器 5.2mm 宽, 82mm 高 -> 100x100 底板只能放 1 排')
for gap in (4,6,8,10):
    pitch=5.207+gap
    n=int(100//pitch)
    print('    间距%dmm: %d 个连接器/底板'%(gap,n))

print()
print('=== 若按组拆底板：每组需要几块底板（按连接器数）===')
for gap in (4,6,8):
    pitch=5.207+gap; per=int(100//pitch)
    print('  间距%dmm, 每底板 %d 连接器:'%(gap,per))
    tot=0
    for g in sorted(gpcb):
        ncon=len([1 for k in d['connectors'] if group(k.split('|')[0])==g])
        if ncon==0: continue
        nb=(ncon+per-1)//per
        tot+=nb
        print('     %-5s %2d 连接器 -> %d 块底板'%(g,ncon,nb))
    print('     合计 %d 块底板'%tot)
    print()
