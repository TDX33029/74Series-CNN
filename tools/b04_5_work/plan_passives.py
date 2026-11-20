import sys, json, math
sys.path.insert(0,r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work')
import layout_model as L

LED_X=3847.0; Q_X=3545.0; R1K_X=3620.75; R10K_X=3469.25
PITCH=122.0; GAP=70.0; BOT=-3146.0

POWER=['LEDP1']
CONTROL=['LED_BUSY','LED_MAC_EN','LED_MEM_STAT_ACK','LED_MEM_STAT_BUSY','LED_MEM_STAT_NCE',
         'LED_MEM_STAT_NOE','LED_REQ_BUSY','LED_REQ_DONE','LED_REQ_START_N','LED_RQ_BUSY1']
DATA=['LED_ACC12','LED_ACC16','LED_DATA7','LED_KXKY_LAST','LED_KX_LAST','LED_LANE_LAST',
      'LED_OC_LAST','LED_OC_LAST_LO_N','LED_PAD_LAST','LED_POINT_LAST']

MODULES={
 'LED_DATA7':        ('Q21004','R31007','R31008'),
 'LED_ACC12':        ('Q21008','R31015','R31016'),
 'LED_ACC16':        ('Q21012','R31023','R31024'),
 'LED_MAC_EN':       ('Q21013','R31025','R1'),
 'LED_MEM_STAT_NCE': ('Q21014','R31026','R2'),
 'LED_MEM_STAT_NOE': ('Q21015','R31027','R3'),
 'LED_KXKY_LAST':    ('Q21016','R31028','R31029'),
 'LED_LANE_LAST':    ('Q21017','R31030','R31031'),
 'LED_MEM_STAT_ACK': ('Q21018','R31032','R31033'),
 'LED_MEM_STAT_BUSY':('Q21019','R31034','R31035'),
 'LED_OC_LAST':      ('Q21020','R31036','R31037'),
 'LED_OC_LAST_LO_N': ('Q21021','R31038','R31039'),
 'LED_PAD_LAST':     ('Q21022','R31040','R31041'),
 'LED_POINT_LAST':   ('Q21023','R31042','R31043'),
 'LED_REQ_START_N':  ('Q21024','R31044','R31045'),
 'LED_RQ_BUSY1':     ('Q21025','R31046','R31047'),
 'LED_BUSY':         ('Q21026','R31048','R31049'),
 'LED_REQ_BUSY':     ('Q21027','R31050','R31051'),
 'LED_REQ_DONE':     ('Q21028','R31052','R31053'),
 'LED_KX_LAST':      ('Q21029','R31054','R31055'),
}

# LED y positions
led_y={}
y=BOT
for d in POWER:
    led_y[d]=round(y,3); y+=GAP
for d in CONTROL:
    led_y[d]=round(y,3); y+=PITCH
y = led_y[CONTROL[-1]]+GAP
for d in DATA:
    led_y[d]=round(y,3); y+=PITCH

plan=[]
for d in POWER+CONTROL+DATA:
    plan.append((d,LED_X,led_y[d],0,1))
plan.append(('RP1',R10K_X,led_y['LEDP1'],90,2))
for d in CONTROL+DATA:
    q,r1,r10=MODULES[d]
    plan.append((q,Q_X,led_y[d],90,2))
    plan.append((r1,R1K_X,led_y[d],90,2))
    plan.append((r10,R10K_X,led_y[d],90,2))

# ---- verify with model ----
chip_final=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work/chip_plan.json'))
allp=[]
for d,(x,y) in chip_final.items():
    allp.append((d,L.pads_at(d,90,x,y)))
for d,x,y,rot,lay in plan:
    allp.append((d,L.pads_at(d,rot,x,y)))
# LED/Q/R pad dims sanity
print('LED pads', L.pads_at('LEDP1',0,0,0))
print('Q pads rot90', L.pads_at('Q21004',90,0,0))
print('R pads rot90', L.pads_at('R31007',90,0,0))
print('RP1 pads rot90', L.pads_at('RP1',90,0,0))

worst=[]
for i in range(len(allp)):
    for j in range(i+1,len(allp)):
        a,b=allp[i],allp[j]
        # skip pairs both on back (Q/R) - same layer check still needed, keep all
        for pa in a[1]:
            for pb in b[1]:
                g=L.pad_gap(pa,pb)
                if g<25: worst.append((round(g,2),a[0],b[0]))
worst.sort()
print('\n=== pairs with gap <25 (all layers, conservative) ===')
seen=set()
for w in worst[:30]:
    k=(w[1],w[2])
    if k in seen: continue
    seen.add(k); print(w)
print('\n=== edge margins ===')
for d,pads in allp:
    x0,x1,y0,y1=L.bbox(pads)
    m=min(x0,L.BW-x1,-y1,y0+L.BH)
    if m<20: print(f"{d:20s} min edge {m:7.2f}")
json.dump([{'des':d,'x':x,'y':y,'rot':rot,'layer':lay} for d,x,y,rot,lay in plan],
          open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work/passive_plan.json','w'),indent=1)
print('\nplan parts',len(plan))
for d,x,y,rot,lay in plan[:12]: print(d,x,y,rot,lay)
