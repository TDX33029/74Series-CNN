import json, math, itertools, sys
sys.path.insert(0,r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work')
from layout_model import chip_pads, pad_dist, cs

BW,BH=3937.0079,3228.3465
LED_X=3847.0; Q_X=3545.0; R10K_X=3469.25; R1K_X=3620.75
PITCH=122; GROUP_GAP=70
MODULES=[
 # (led, q, r1k, r10k)
 ('LED_DATA2','Q4003','R4005','R4006'),
 ('LED_DATA3','Q4004','R4007','R4008'),
 ('LED_C1_KX_LAST_LO_N','Q4005','R4009','R1'),
 ('LED_C1_KY_LAST_LO_N','Q4006','R4010','R2'),
 ('LED_C1_MAC_EN','Q4007','R3','R4011'),
 ('LED_C1_OX_LAST_LO_N','Q4008','R4012','R4'),
 ('LED_C1_OX_LAST','Q4009','R4013','R4014'),
 ('LED_C1_OY_LAST','Q4010','R4015','R4016'),
 ('LED_C1_OY_LAST_LO_N','Q4011','R4017','R4018'),
 ('LED_C1_KX_LAST','Q4012','R4019','R4020'),
 ('LED_C1_KY_LAST','Q4013','R4021','R4022'),
 ('LED_C1_SP_LAST','Q4014','R4023','R4024'),
 ('LED_C1_SP_LAST_HI_N','Q4015','R4025','R4026'),
 ('LED_C1_SP_LAST_LO_N','Q4016','R4027','R4028'),
 ('LED_C1_KX_PE_N','Q4017','R4029','R4030'),
 ('LED_C1_KY_PE_N','Q4018','R4031','R4032'),
 ('LED_C1_OX_PE_N','Q4019','R4033','R4034'),
 ('LED_C1_OY_EN','Q4020','R4035','R4036'),
 ('LED_C1_OY_PE_N','Q4021','R4037','R4038'),
 ('LED_C1_KY_EN','Q4022','R4039','R4040'),
 ('LEDP1',None,None,'RP1'),
]
CONTROL=sorted([m[0] for m in MODULES if m[0].startswith('LED_C1_')])
DATA=['LED_DATA2','LED_DATA3']
order=['LEDP1']+CONTROL+DATA
assert len(order)==21, len(order)
assert set(order)==set(m[0] for m in MODULES)

rows={}
y=-3146.0
prev_group=None
for i,led in enumerate(order):
    grp='P' if led=='LEDP1' else ('C' if led.startswith('LED_C1_') else 'D')
    if i>0:
        y += PITCH + (GROUP_GAP if grp!=prev_group else 0)
    rows[led]=round(y,2); prev_group=grp
mod={m[0]:m for m in MODULES}

# pad generation
def led_pads(x,y):
    return [(x-50,y,'C',55.1,55.1),(x+50,y,'C',55.1,55.1)]
def q_pads(x,y):
    # rot90 of measured rot0 offsets
    o=[(39.42,-37.41),(39.42,37.39),(-39.39,0.0)]
    return [(x+(-dy),y+dx,'R',39.4,25.6) for dx,dy in o]
def r_pads(x,y):
    o=[(17.0,0.0),(-17.1,0.0)]
    return [(x+(-dy),y+dx,'R',22.3,21.3) for dx,dy in o]

CH=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work/chip_plan.json'))
pads=[]
for des,(cx,cy) in CH.items():
    for p in chip_pads(des,cx,cy): pads.append((des,)+p)
for led,y in rows.items():
    m=mod[led]
    for p in led_pads(LED_X,y): pads.append((led,)+p)
    if m[1]: 
        for p in q_pads(Q_X,y): pads.append((m[1],)+p)
        for p in r_pads(R1K_X,y): pads.append((m[2],)+p)
    for p in r_pads(R10K_X,y): pads.append((m[3],)+p)
# header
for x in (45,145):
    for i in range(32): pads.append(('J20304',x,-70-100*i,'C',63,63))

mind=1e9; worst=None
by={}
for p in pads: by.setdefault(p[0],[]).append(p[1:])
names=list(by)
for a,b in itertools.combinations(names,2):
    if a=='J20304' and b=='J20304': continue
    for p1 in by[a]:
        for p2 in by[b]:
            dd=pad_dist(p1,p2)
            if dd<mind: mind=dd; worst=(a,b,p1[:2],p2[:2])
print('min pad distance overall',round(mind,2),worst)
# per-category
def cat(n):
    if n=='J20304': return 'HDR'
    if n.startswith('LED'): return 'LED'
    if n.startswith('Q'): return 'Q'
    if n.startswith('R'): return 'R'
    return 'U'
for c1,c2 in [('U','Q'),('U','R'),('U','LED'),('Q','R'),('Q','LED'),('R','LED'),('Q','Q'),('R','R'),('LED','LED'),('HDR','LED'),('HDR','Q'),('HDR','R')]:
    m=1e9; w=None
    for a in names:
        if cat(a)!=c1: continue
        for b in names:
            if cat(b)!=c2 or a==b: continue
            for p1 in by[a]:
                for p2 in by[b]:
                    dd=pad_dist(p1,p2)
                    if dd<m: m=dd; w=(a,b)
    if m<1e8: print(f'{c1}-{c2}: {m:.2f} {w}')
# edges
e=1e9; ew=None
for n,pl in by.items():
    for x,y,k,w,h in pl:
        v=min(x-w/2, BW-(x+w/2), y+h/2, (y-h/2)+BH)
        if v<e: e=v; ew=(n,round(v,2),round(x,1),round(y,1))
print('min edge',round(e,2),ew)
print('rows:')
for led in order: print(' ',led,rows[led])
json.dump({'rows':rows,'modules':{m[0]:{'led':m[0],'q':m[1],'r1k':m[2],'r10k':m[3]} for m in MODULES},
           'x':{'led':LED_X,'q':Q_X,'r10k':R10K_X,'r1k':R1K_X}},open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work/passive_plan.json','w'),indent=1)
