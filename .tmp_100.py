import json,collections,re
d=json.load(open('Simulation5/reports/CONN64_MAP_20261211.json',encoding='utf-8'))
conns=d['connectors']

# Group each connector by its composite group
def group(board):
    for pat,g in [(r'^B01_','B01'),(r'^B02_','B02'),(r'^B03-\d','B03'),
        (r'^B04R_','B04R'),(r'^B05[AR]_','B05'),(r'^B06[AR]_','B06'),
        (r'^B07[AR]_','B07'),(r'^B08[AR]_','B08'),(r'^B09[AR]_','B09'),
        (r'^B10[AR]_','B10'),(r'^B11-','B11'),(r'^B12-','B12'),(r'^B13','B13')]:
        if re.match(pat,board): return g
    return board

gcon=collections.defaultdict(list)
for k in conns:
    b,r=k.split('|')
    gcon[group(b)].append((b,r))
print('=== 64P 连接器按组归属 ===')
tot=0
for g in sorted(gcon):
    print('  %-5s %2d 个: %s'%(g,len(gcon[g]),[x[1] for x in gcon[g]]))
    tot+=len(gcon[g])
print('  合计 %d 个 64P 连接器'%tot)
print()
print('=== 100x100mm 底板容量（连接器 5.207 x 81.96 mm，只能 1 排）===')
for gap in (2,3,4,5,6,8):
    pitch=5.207+gap
    n=int(100//pitch)
    print('  间距 %2dmm -> 节距 %.2fmm -> %d 个/底板'%(gap,pitch,n))
