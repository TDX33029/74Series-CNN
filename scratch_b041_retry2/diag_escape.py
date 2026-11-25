import json, math, sys
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)

def probe(net, des, pin, R=160):
    pads=[p for p in r.nets[net] if p.des==des and p.pin==pin]
    if not pads:
        print('no pad',net,des,pin); return
    pad=pads[0]
    l=pad.layers[0]
    own_t,own_v=r.own_sets(net)
    cx,cy=pad.x,pad.y
    free=[]
    vias=[]
    ix0=max(0,int((cx-R-r.xmin)/m.STEP)); ix1=min(r.nx-1,int((cx+R-r.xmin)/m.STEP))
    iy0=max(0,int((cy-R-r.ymin)/m.STEP)); iy1=min(r.ny-1,int((cy+R-r.ymin)/m.STEP))
    for ix in range(ix0,ix1+1):
        for iy in range(iy0,iy1+1):
            x=r.gx(ix); y=r.gy(iy)
            if math.hypot(x-cx,y-cy)>R: continue
            idx=iy*r.nx+ix
            tb = (r.pad_count_track[l][idx]!=0 and not (idx in own_t[l] and r.pad_count_track[l][idx]==1)) or (r.occ_track[l][idx]!=0 and r.occ_track[l][idx]!=r.net_val[net])
            if not tb:
                free.append((math.hypot(x-cx,y-cy),x,y))
            vo=True
            for ll in range(r.NL):
                if r.pad_count_via[ll][idx]:
                    vo=False; break
                v=r.occ_via[ll][idx]
                if v!=0 and v!=r.net_val[net]:
                    vo=False; break
            if vo:
                vias.append((math.hypot(x-cx,y-cy),x,y))
    free.sort(); vias.sort()
    print('=== %s %s.%s layer=%d pos=(%s,%s) own pad rmin=%.1f'%(net,des,pin,l,cx,cy,pad.rmin))
    print('  free track cells: %d; nearest 8:'%len(free))
    for f in free[:8]: print('    d=%.1f (%.1f,%.1f)'%f)
    print('  via-ok cells: %d; nearest 8:'%len(vias))
    for v in vias[:8]: print('    d=%.1f (%.1f,%.1f)'%v)

probe('C1_ACC21','R31034','2')
probe('DATA1','R4004','2')
# Also: which pads are connected baseline for these nets: check connectivity groups via copper? just report pad list
for net in ('C1_ACC21','DATA1'):
    print(net,'pads:')
    for p in r.nets[net]:
        print('  ',p.des,p.pin,'layer(s)',p.layers,'pos',p.x,p.y,'w/h',p.w,p.h,p.kind)
