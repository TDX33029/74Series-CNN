import json, math, sys
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m

DUMP=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json'
OLDPLAN=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/plan.json'
OUT=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/plans/B04-1_CONV1/retry2/plan_data7.json'
SIX=['C1_REQ_QSTB','C1_REQ_START','DATA3','DATA4','DATA5','DATA6']
TARGET='DATA7'

# tighter model: 5 mil track, 6.5 mil clearance, 20 mil from bbox edge
m.TRACK_W=6.0; m.CLR=6.5
m.PAD_MARGIN=m.CLR+m.TRACK_W/2.0
m.TRACK_CLEAR=m.TRACK_W+m.CLR
m.VIA_TRACK_CLEAR=m.VIA_R+m.TRACK_W/2.0+m.CLR
m.VIA_VIA_CLEAR=m.VIA_D+m.CLR
m.EDGE_TRACK=30.0
m.EDGE_VIA=40.0

dump=json.load(open(DUMP,encoding='utf-8'))
r=m.Router(dump)

def stamp_existing(x1,y1,x2,y2,w,val,layer=None,layers=None,isvia=False):
    pass

# custom seed of existing copper as obstacles: 10 mil optics
val_for={}
def val(net):
    return r.net_val[net]

seeded=0
for ln in dump['copper']['lines']:
    net=(ln.get('net') or '').strip()
    if not net or net==TARGET or ln.get('layer') not in r.LAYERS: continue
    l=r.LAYERS.index(ln['layer']); w=ln.get('lineWidth',10)
    v=val(net)
    x1,y1,x2,y2=ln['startX'],ln['startY'],ln['endX'],ln['endY']
    r.stamp_seg([r.occ_track[l], r.occ_via[l]], x1,y1,x2,y2, 5.0+w/2.0+6.5, v)
    r.stamp_seg([r.occ_via[l]], x1,y1,x2,y2, 12.0+w/2.0+6.5, v)
    r.segs[l].append((x1,y1,x2,y2,net))
    seeded+=1
for vinfo in dump['copper']['vias']:
    net=(vinfo.get('net') or '').strip()
    if not net or net==TARGET: continue
    v=val(net); R=(vinfo.get('diameter') or 24)/2.0
    for l in range(r.NL):
        r.stamp_disc([r.occ_track[l]], vinfo['x'],vinfo['y'], 12.0+5.0+6.5, v)
        r.stamp_disc([r.occ_via[l]], vinfo['x'],vinfo['y'], 12.0+12.0+6.5, v)
    r.vias.append((vinfo['x'],vinfo['y'],net))
    seeded+=1

# seed the 6 planned nets as obstacles (they will be applied before DATA7)
old={e['net']:e for e in json.load(open(OLDPLAN,encoding='utf-8'))}
for net in SIX:
    e=old[net]
    if net not in r.net_val:
        print('WARN net not in pads',net); continue
    v=val(net)
    for ln in e['lines']:
        l=int(ln['Layer']); x1,y1,x2,y2=ln['X1'],ln['Y1'],ln['X2'],ln['Y2']
        r.stamp_seg([r.occ_track[l], r.occ_via[l]], x1,y1,x2,y2, 5.0+5.0+6.5, v)
        r.stamp_seg([r.occ_via[l]], x1,y1,x2,y2, 12.0+5.0+6.5, v)
        r.segs[l].append((x1,y1,x2,y2,net))
        seeded+=1
    for xy in e['vias']:
        for l in range(r.NL):
            r.stamp_disc([r.occ_track[l]], xy[0],xy[1], 12.0+5.0+6.5, v)
            r.stamp_disc([r.occ_via[l]], xy[0],xy[1], 12.0+12.0+6.5, v)
        r.vias.append((xy[0],xy[1],net))
        seeded+=1
print('custom seeded',seeded,'objects')

ok,why=r.route_net(TARGET,max_states=4000000)
print('route',TARGET,ok,why,'tracks',r.stats['tracks'],'vias',r.stats['vias'],'len',round(r.stats['length'],1))
if not ok:
    sys.exit(2)
p=r.plan[TARGET]
# geometry audit
X0,X1,Y0,Y1=0.0,3937.0079,-3228.3465,0.0
mn=1e9; worst=None
for ln in p['lines']:
    x1,y1,x2,y2=ln['X1'],ln['Y1'],ln['X2'],ln['Y2']
    d=min(min(x1,x2)-X0, X1-max(x1,x2), min(y1,y2)-Y0, Y1-max(y1,y2))-2.5
    if d<mn: mn=d; worst=ln
print('min edge clearance (track copper): %.2f mil'%mn, worst)
print('angles:')
from collections import Counter
c=Counter()
for ln in p['lines']:
    dx=ln['X2']-ln['X1']; dy=ln['Y2']-ln['Y1']
    if abs(dy)<1e-9: c['H']+=1
    elif abs(dx)<1e-9: c['V']+=1
    elif abs(abs(dx)-abs(dy))<1e-6: c['D45']+=1
    else: c['OTHER']+=1
print(c)
out=[{'net':TARGET,'width':6.0,'lines':p['lines'],'vias':p['vias'],'failed':False}]
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,len(p['lines']),'lines',len(p['vias']),'vias')
