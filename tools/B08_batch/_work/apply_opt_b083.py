#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 opt_b083_u.py 的 U 结果与 LED/Q/R/RP 阶段B合并成完整 layout.json。"""
import json, sys, re

BOARD='tools/B08_batch/data/B08-3_FC1_board.json'
OPT=sys.argv[1]
OUT=sys.argv[2]
b=json.load(open(BOARD,encoding='utf-8'))
md={c['des']:c for c in b['comps']}
opt=json.load(open(OPT,encoding='utf-8'))
xs=opt['xs']; bins=opt['bins']; phases=opt['phases']

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)

layout={}
for i,(x,bl,ph) in enumerate(zip(xs,bins,phases)):
    top=-20.0-ph-fpLW(md[bl[0]]['fp'])[0]/2
    y=top
    for k,d in enumerate(bl):
        L=fpLW(md[d]['fp'])[0]
        if k>0:
            Lp=fpLW(md[bl[k-1]]['fp'])[0]
            gap=8.0 if len(bl)>=4 else (14.0 if (L>=950 or Lp>=950) else 12.0)
            y-=(Lp/2+L/2+gap)
        layout[d]={'x':round(x,2),'y':round(y,2),'rot':90,'layer':1}

# 阶段B（与 gen_layout_b083 相同）
DATA=['LED_DATA0','LED_DATA1','LED_DATA2','LED_DATA3','LED_DATA5','LED_DATA6',
      'LED_PSUM0','LED_PSUM1','LED_PSUM2','LED_PSUM3','LED_PSUM_C0']
CTRL=['LED_A_LAT0','LED_A_LAT1','LED_A_LAT2','LED_A_LOAD','LED_B_LOAD',
      'LED_CLK','LED_FC1_REQ_QSTB','LED_MEM_STAT_NWE','LED_SHIFT_EN']
seq=[]; y=-560.0
for d in DATA: seq.append((d,y,'数据')); y-=122.0
y-=70.0
for d in CTRL: seq.append((d,y,'控制')); y-=122.0
y-=70.0
seq.append(('LEDP1',y,'电源'))
for d,yy,g in seq: layout[d]={'x':3845.5,'y':round(yy,2),'rot':0,'layer':1}

qs=[c for c in b['comps'] if c['des'].startswith('Q')]
rs=[c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps=[c for c in b['comps'] if c['des'].startswith('RP')]
uq,ur=set(),set()
for d,yy,g in seq:
    if d=='LEDP1':
        layout[rps[0]['des']]={'x':3535.0,'y':round(yy,2),'rot':90,'layer':2}; continue
    lnets={p['net'] for p in md[d]['pins'] if p.get('net')}
    q=[z for z in qs if z['des'] not in uq and any(p['net'] in lnets for p in z['pins'])][0]
    uq.add(q['des'])
    qsig={p['net'] for p in q['pins'] if p.get('net')}-lnets-{'GND'}
    rsig=[z for z in rs if z['des'] not in ur and any(p['net'] in qsig and str(p['n'])=='1' for p in z['pins'])][0]
    rpul=[z for z in rs if z['des'] not in ur and any(p['net'] in lnets and str(p['n'])=='2' for p in z['pins'])][0]
    ur|={rsig['des'],rpul['des']}
    layout[q['des']]={'x':3535.0,'y':round(yy,2),'rot':90,'layer':2}
    layout[rpul['des']]={'x':3603.0,'y':round(yy,2),'rot':90,'layer':2}
    layout[rsig['des']]={'x':3467.0,'y':round(yy,2),'rot':90,'layer':2}
assert len(layout)==106
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,len(layout))
