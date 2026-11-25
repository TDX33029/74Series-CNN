import json, sys
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)
seed=build_seed(dump,{'C1_ACC21','DATA1'})
r.seed_plan(seed)
for net,des,pin in [('C1_ACC21','R31034','2'),('DATA1','R4004','2')]:
    pad=[p for p in r.nets[net] if p.des==des and p.pin==pin][0]
    own_t,own_v=r.own_sets(net)
    print('===',net,des,pin,'ix,iy',pad.ix,pad.iy,'layer',pad.layers)
    for l in pad.layers:
        idx=pad.iy*r.nx+pad.ix
        print('  l',l,'pad_count_track',r.pad_count_track[l][idx],'own?',idx in own_t[l],'occ_track',r.occ_track[l][idx],'netval',r.net_val[net])
    for l in range(r.NL):
        idx=pad.iy*r.nx+pad.ix
        print('  via l',l,'pad_count_via',r.pad_count_via[l][idx],'occ_via',r.occ_via[l][idx])
    # try pair with goal-center relaxed check: count neighbors
    cnt=0
    for l in pad.layers:
        for dx,dy,_ in m.DIRS:
            nx2,ny2=pad.ix+dx,pad.iy+dy
            idx=ny2*r.nx+nx2
            c=r.pad_count_track[l][idx]
            blocked = (c and not (idx in own_t[l] and c==1)) or (r.occ_track[l][idx]!=0 and r.occ_track[l][idx]!=r.net_val[net])
            if not blocked: cnt+=1
    print('  free neighbor steps across goal layers:',cnt)
