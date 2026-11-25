import json, sys, math
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed
dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{'C1_ACC21','DATA1'}))

def ascii_win(cx,cy,layer,hw=45,hh=26):
    print('=== map center (%.0f,%.0f) layer idx %d'%(cx,cy,layer))
    for dy in range(hh,-hh-1,-1):
        row=''
        for dx in range(-hw,hw+1):
            ix=int(round((cx+dx*5-r.xmin)/5)); iy=int(round((cy+dy*5-r.ymin)/5))
            idx=iy*r.nx+ix
            p=r.pad_count_track[layer][idx]; o=r.occ_track[layer][idx]
            row += '#' if p else ('X' if o else '.')
        print('%6.0f %s'%(cy+dy*5,row))
print('=== list copper near R31034.2 bottom')
for ln in dump['copper']['lines']:
    if ln['layer']!=2: continue
    x1,y1,x2,y2=ln['startX'],ln['startY'],ln['endX'],ln['endY']
    dx,dy=x2-x1,y2-y1; l2=dx*dx+dy*dy
    for (cx,cy) in [(3467,-1281),(3378.7,-732.3),(3467,-671)]:
        t=max(0,min(1,((cx-x1)*dx+(cy-y1)*dy)/l2)) if l2 else 0
        d=math.hypot(cx-(x1+t*dx),cy-(y1+t*dy))
        if d<80: print(' around(%.0f,%.0f) LINE net=%s d=%.1f w=%s (%s,%s)-(%s,%s)'%(cx,cy,ln.get('net'),d,ln.get('lineWidth'),round(x1,1),round(y1,1),round(x2,1),round(y2,1)))
for v in dump['copper']['vias']:
    for (cx,cy) in [(3467,-1281),(3378.7,-732.3),(3467,-671)]:
        d=math.hypot(cx-v['x'],cy-v['y'])
        if d<80: print(' around(%.0f,%.0f) VIA net=%s d=%.1f (%s,%s) dia=%s'%(cx,cy,v.get('net'),d,round(v['x'],1),round(v['y'],1),v.get('diameter')))
ascii_win(3467,-1281,1)
ascii_win(3378.7,-732.3,1,45,24)
