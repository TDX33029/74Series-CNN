#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08-5_FC1 完整阶段A+B 布局生成器（纯离线，不碰EDA）。"""
import json,re,sys,collections,math

BOARD='tools/B08_batch/data/B08-5_FC1_board.json'
OUTF='tools/B08_batch/plans/B08-5_FC1/layout.json'

b=json.load(open(BOARD,encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 0.0

# ---------- 排针理想 y ----------
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={}
for c in b['comps']:
    if not c['des'].startswith('U'):continue
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[c['des']]=sum(net_y[n] for n in jn)/len(jn) if jn else None
# 无排针网络芯片: 按网表强连接邻居的理想y代入
ideal['U9005']=(ideal['U9125']+ideal['U9015'])/2   # -1363.75
ideal['U9123']=ideal['U9118']                       # -920
ideal['U9124']=ideal['U9118']                       # -920

L={c['des']:fpL(c['fp']) for c in b['comps']}

# ---------- 阶段A: U 分8列 ----------
# 列 x：前7列标准DIP间距(约400~420mil)，第8列为 PDIP-28 预留 582mil 与 c7 间隔
COLS=[
 375.0,   # c1
 770.0,   # c2
 1184.3,  # c3
 1592.3,  # c4
 2000.0,  # c5
 2410.0,  # c6
 2818.0,  # c7
 3400.0,  # c8 (PDIP-28 单列)
]
COL_ASSIGN=[
 ['U9099','U9093','U9094'],                 # c1 SUM 强连接簇 (10/6/6 jNets)
 ['U9135','U9015','U9083'],                 # c2 (10/8/3)
 ['U9130','U9131','U9117','U9005'],          # c3 控制/顶部
 ['U9121','U9123','U9125'],                  # c4 (1/0/4)
 ['U9088','U9014','U9016','U9012'],          # c5
 ['U9126','U9127','U9128','U9129'],          # c6
 ['U9120','U9122','U9124'],                  # c7 神经元阵列(紧邻c8)
 ['U9118','U9119'],                          # c8 PDIP-28 双片(12网强连接)
]
allu=set(c['des'] for c in b['comps'] if c['des'].startswith('U'))
flat=[d for col in COL_ASSIGN for d in col]
assert len(flat)==26 and set(flat)==allu and len(set(flat))==26, (len(flat),allu-set(flat),set(flat)-allu)

layout={}
u_rows=[]
GAP=10.0
TOP=-14.0   # body 顶边锚点(y向下为负, 靠近0为顶)
BOT=-3205.0 # body 底边

for ci,(x,col) in enumerate(zip(COLS,COL_ASSIGN)):
    order=sorted(col,key=lambda d:-ideal[d])  # 理想y大(靠顶)在前
    # 期望位置=理想y, 从上往下推挤保证本体不重叠
    ys={d:ideal[d] for d in order}
    for k in range(1,len(order)):
        prev,cur=order[k-1],order[k]
        miny=ys[prev]-L[prev]/2-GAP-L[cur]/2
        if ys[cur]>miny: ys[cur]=miny
    # 整列平移使全部本体落入板内(保持列内间隙不变)
    top_edge=max(ys[d]+L[d]/2 for d in order)
    bot_edge=min(ys[d]-L[d]/2 for d in order)
    if top_edge>TOP:
        sh=TOP-top_edge
        ys={d:ys[d]+sh for d in order}
    else:
        bot_edge=min(ys[d]-L[d]/2 for d in order)
        if bot_edge<BOT:
            sh=BOT-bot_edge
            ys={d:ys[d]+sh for d in order}
    # 复核: 若仍越界说明列总长超出容量(应提前调整列分配)
    assert max(ys[d]+L[d]/2 for d in order)<=TOP+0.01, ('top over',col)
    assert min(ys[d]-L[d]/2 for d in order)>=BOT-0.01, ('bot over',col)
    for d in order:
        layout[d]={'x':x,'y':round(ys[d],2),'rot':90,'layer':1}
        u_rows.append((ci+1,x,d,ys[d],ideal[d],L[d]))

# ---------- 阶段B: LED 21 单列 122/192 ----------
LED_X=3845.5
DATA=['LED_DATA2','LED_FC1_ACC23','LED_NEURON31_LO_N','LED_BYTE_LAST',
      'LED_IMAGE_LAST','LED_LAST_NEURON','LED_LAST_POINT','LED_NEURON_LAST',
      'LED_POINT_LAST','LED_NOT_INDEX_LAST','LED_MEM_STAT_DONE']
CTRL=['LED_MAC_EN','LED_MEM_STAT_NCE','LED_MEM_STAT_NOE','LED_DONE_I',
      'LED_LANE_LAST','LED_NSTART_ANY','LED_REQ_START_N','LED_START_ANY',
      'LED_FC1_BUSY']
led_names=DATA+CTRL+['LEDP1']
assert len(led_names)==21 and set(led_names)==set(c['des'] for c in b['comps'] if c['des'].startswith('LED'))
led_y={}
for i,d in enumerate(DATA): led_y[d]=-560.0-122.0*i
for i,d in enumerate(CTRL): led_y[d]=-1972.0-122.0*i
led_y['LEDP1']=-3140.0
for d in led_names:
    layout[d]={'x':LED_X,'y':led_y[d],'rot':0,'layer':1}

# ---------- Q/R/RP 按网表配对 ----------
qs=[c for c in b['comps'] if c['des'].startswith('Q')]
rs=[c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps=[c for c in b['comps'] if c['des'].startswith('RP')]
byq={c['des']:c for c in qs}; byr={c['des']:c for c in rs}
idx=collections.defaultdict(list)
for typ,arr in [('Q',qs),('R',rs)]:
    for c in arr:
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP and not p['net'].startswith('UNCONNECTED'):
                idx[p['net']].append((typ,c['des']))

Q_X=3535.0; R_LED_X=3610.0; R_BASE_X=3460.0; RP_X=3535.0
pair_rows=[]
usedq,usedr=set(),set()
for pos,d in enumerate(DATA+CTRL):
    led=cs[d]
    lnets=set(p['net'] for p in led['pins'])
    # Q: LED 网直连
    qc=[]
    for n in lnets: qc+=[t[1] for t in idx.get(n,[]) if t[0]=='Q']
    qdes=sorted(set(qc))[0]
    q=byq[qdes]
    qnets=set(p['net'] for p in q['pins'])
    # LED 侧电阻: 接 LED 另一网且带 +VLED
    other=[n for n in lnets if n not in qnets]
    rled=[t[1] for n in other for t in idx.get(n,[]) if t[0]=='R']
    rled=[r for r in rled if r not in usedr]
    # Q 基极电阻: 接 Q 非电源网
    qsig=[n for n in qnets if n not in lnets and norm(n) not in SKIP]
    rbase=[t[1] for n in qsig for t in idx.get(n,[]) if t[0]=='R']
    rbase=[r for r in rbase if r not in usedr and r not in rled]
    assert rled and rbase and qdes not in usedq, (d,qdes,rled,rbase)
    rled,rbase=rled[0],rbase[0]
    assert rled not in usedr and rbase not in usedr,(rled,rbase)
    usedq.add(qdes);usedr.add(rled);usedr.add(rbase)
    y=led_y[d]
    layout[qdes]={'x':Q_X,'y':y,'rot':90,'layer':2}
    layout[rled]={'x':R_LED_X,'y':y,'rot':90,'layer':2}
    layout[rbase]={'x':R_BASE_X,'y':y,'rot':90,'layer':2}
    pair_rows.append((d,y,qdes,rled,rbase))
assert usedq==set(c['des'] for c in qs) and usedr==set(c['des'] for c in rs)
assert len(rps)==1
layout[rps[0]['des']]={'x':RP_X,'y':led_y['LEDP1'],'rot':90,'layer':2}

json.dump(layout,open(OUTF,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUTF,'entries',len(layout),'(U=26 LED=21 Q=%d R=%d RP=%d)'%(len(qs),len(rs),len(rps)))
print('\n[U列分配]')
for ci,x,d,y,idealv,Lv in u_rows:
    print('  c%d x=%-7.1f %-6s y=%8.1f ideal=%8.1f L=%6.1f'%(ci,x,d,y,idealv,Lv))
print('\n[LED配对]')
for d,y,q,r1,r2 in pair_rows:
    print('  %-20s y=%7.1f Q=%-7s Rled=%-7s Rbase=%s'%(d,y,q,r1,r2))
print('  LEDP1 y=%.1f RP1@%.0f'%(led_y['LEDP1'],RP_X))
