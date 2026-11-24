import json, sys, time
sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
from collections import Counter

d = json.load(open('tools/B06_batch/route_b062/B06-2_clean.json', encoding='utf-8'))
r = m.Router(d)
g = r.net_order(); right = g['right']
target = sys.argv[1]; idx = right.index(target)
for n in right[:idx]:
    r.route_net(n)
print('pre tracks', r.stats['tracks'], 'vias', r.stats['vias'])

# inspect occupancy around both pads and the straight corridor between them
pads = r.nets[target]
x0 = min(p.x for p in pads); x1 = max(p.x for p in pads)
y0 = min(p.y for p in pads); y1 = max(p.y for p in pads)
print('target pads', [(p.des,p.pin,p.x,p.y) for p in pads], 'box', x0,x1,y0,y1)
B = 40.0
cnt = Counter()
for l in range(r.NL):
    arr = r.occ_track[l]
    for x in range(int((x0 - B - r.xmin)//5), int((x1 + B - r.xmin)//5)+1):
        for y in range(int((y0 - B - r.ymin)//5), int((y1 + B - r.ymin)//5)+1):
            v = arr[y*r.nx + x]
            if v: cnt[v] += 1
print('blocking nets by cells:', [(list(r.net_ids.keys())[vv-1], c) for vv, c in cnt.most_common(15)])
# Also report free-space reachability of the two pad nodes
for p in pads:
    idxp = p.iy*r.nx + p.ix
    l = p.layers[0]
    print(p.des, p.pin, 'node padcount', r.pad_count_track[l][idxp], 'occ', r.occ_track[l][idxp], 'layers', p.layers)
