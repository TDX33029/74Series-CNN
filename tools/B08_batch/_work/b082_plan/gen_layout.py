#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B08-2_FC1 完整阶段A+B layout.json（离线）。
U: 8列 rot90 layer1；LED: 21个 x=3846 节距122/跨组192 layer1 rot0；
Q: 20个 x=3535 rot90 layer2；R: 40个 x=3467/3603 rot90 layer2；RP1: x=3535 rot90 layer2。
U 放置采用逐列搜索 (start_y, gap) 使同列间隙8~12mil、跨列焊盘净距达标。
"""
import json, sys, io, math, re, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r'D:\Document\tempPrj\74Series-CNN'
B = json.load(open(ROOT + r'\tools\B08_batch\data\B08-2_FC1_board.json', encoding='utf-8'))
comps = B['comps']; by = {c['des']: c for c in comps}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
CLEAR = 6.0; EDGE = 11.8; THSMD = 25.0
X0, YT, BW, BH = 0.0, 0.0, 3937.0079, 3228.3465
Y0 = -BH

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def rotp(dx,dy,deg):
    t=math.radians(deg); return (dx*math.cos(t)+dy*math.sin(t), -dx*math.sin(t)+dy*math.cos(t))

def pads_at(c, nx, ny, nrot):
    """返回旋转+平移后该器件焊盘 [(x,y,r,net)]。make_layout_dump 用 R(-delta)。"""
    old = float(c.get('rot',0)); delta = nrot-old
    out=[]
    for p in c.get('pins',[]):
        pa = p.get('pad') or []
        r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        dx,dy = p['x']-c['x'], p['y']-c['y']
        if abs(delta)>0.01:
            rx,ry = rotp(dx,dy,-delta)
        else:
            rx,ry = dx,dy
        out.append((nx+rx, ny+ry, r, p.get('net') or ''))
    return out

# ---------- J ideal y ----------
j = next(c for c in comps if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
def ideal(des):
    nets=set(p['net'] for p in by[des]['pins'] if p['net'])
    jn=[n for n in nets if n in net_y]
    return sum(net_y[n] for n in jn)/len(jn) if jn else None
def nj(des):
    nets=set(p['net'] for p in by[des]['pins'] if p['net'])
    return len([n for n in nets if n in net_y])

# ---------- U 列分配 ----------
# 列 x：逐列按焊盘 x 半幅(DIP28=342.5/DIP16=181.5/PDIP20=192)+6mil 推得。
# PDIP28 两列间距 536mil(焊盘交叉错开 7mil) —— 避开 J(x=45/145) 且不撞 LED(x=3846)。
COLS=[375,907,1442,1974,2340,2701,3077.5,3530]
COL_CHIPS=[
 ['U9075','U9076','U9077','U9078'],
 ['U9067','U9068'],
 ['U9069','U9070'],
 ['U9080','U9081','U9082','U9187'],
 ['U9053','U9054','U9055','U9056'],
 ['U9059','U9060','U9061','U9062'],
 ['U9085','U9086','U9051'],
 ['U9052','U9057','U9058'],
]
assert sum(len(x) for x in COL_CHIPS)==26

# 有序：同列内按 ideal y 降序（y大在上）；PDIP-28(无J网)强制置顶
def order_col(lst):
    def key(d):
        v=ideal(d)
        big = 'PDIP-28' in by[d]['fp']
        return (1 if big else 0, -(v if v is not None else -99999))
    return sorted(lst, key=key)

# 全局已放置: list of (des, layer, pads)
placed=[]
def verify_candidate(des,nx,ny,nrot,gaplist=None):
    c=by[des]; ps=pads_at(c,nx,ny,nrot)
    # 越界
    for x,y,r,net in ps:
        if x-r<X0+EDGE or x+r>X0+BW-EDGE or y-r<Y0+EDGE or y+r>YT-EDGE:
            return False
    for od,ol,ops in placed:
        if ol!=1: continue
        for a in ps:
            for b in ops:
                if a[3] and b[3] and a[3]==b[3]: continue
                if math.hypot(a[0]-b[0],a[1]-b[1])-a[2]-b[2] < CLEAR:
                    return False
    return True

layout={}
for ci,(colx,lst) in enumerate(zip(COLS,COL_CHIPS)):
    order=order_col(lst)
    Ls=[fpLW(by[d]['fp'])[0] for d in order]
    # 搜索 start_y(顶片中心) 与 gap
    best=None
    gaps = [10.0,11.0,9.0,12.0,8.0] if len(order)<=3 else [10.0,11.0,9.0,12.0,8.0,7.0,6.0,5.0,4.0]
    for gap in gaps:
        # start_y 上界：顶片焊盘不越上边（rot90 后 y 方向焊盘半幅=原 x 偏移 max）
        def yoff90(d):
            c=by[d]
            return max(max(abs(p['x']-c['x']),abs(p['y']-c['y'])) for p in c['pins'])
        topoff=yoff90(order[0])+36
        maxstart=-EDGE-topoff
        # 下界估计
        for st in [maxstart-k*1.0 for k in range(0,1401,2)]:
            ys=[]; y=st
            for k,d in enumerate(order):
                if k>0:
                    y = ys[-1] - Ls[k-1]/2 - gap - Ls[k]/2
                ys.append(y)
            # 底片越界检查
            botoff=yoff90(order[-1])+36
            if ys[-1]-botoff < Y0+EDGE: continue
            # 同列本体间隙已是 gap; 逐片验证跨列
            ok=True
            for d,y in zip(order,ys):
                if not verify_candidate(d,colx,y,90): ok=False;break
            if ok:
                # 目标: 尽量贴近各片 ideal y（有J网的）
                devs=0; cnt=0
                for d,y in zip(order,ys):
                    iv=ideal(d)
                    if iv is not None: devs+=abs(y-iv); cnt+=1
                score=devs/max(cnt,1)
                if best is None or score<best[0]: best=(score,ys,gap)
                break
    if best is None:
        print(f'!! 列{ci} x={colx} 无解: {order}')
        sys.exit(2)
    score,ys,gap=best
    for d,y in zip(order,ys):
        layout[d]={'x':colx,'y':round(y,2),'rot':90,'layer':1}
        placed.append((d,1,pads_at(by[d],colx,y,90)))
    print(f'列{ci} x={colx} gap={gap} 偏差分={score:.0f}: '+', '.join(f'{d}@{y:.0f}' for d,y in zip(order,ys)))

# ---------- LED 分组与 y ----------
DATA=['LED_PSUM4','LED_PSUM5','LED_PSUM6','LED_PSUM7','LED_PSUM8','LED_PSUM9','LED_PSUM10','LED_PSUM11',
      'LED_PSUM12','LED_PSUM13','LED_PSUM14','LED_PSUM_C1','LED_PSUM_C2',
      'LED_S12_10','LED_S12_11','LED_S12_12','LED_S12_13']
CTRL=['LED_SHIFT_EN','LED_MEM_STAT_BUSY','LED_CLK']
POWER=['LEDP1']
assert len(DATA)+len(CTRL)+len(POWER)==21
LEDX=3846.0; PITCH=122.0; CROSS=192.0
yled={}; y=-77.0
for d in DATA: yled[d]=y; y-=PITCH
y-=CROSS-PITCH
for d in CTRL: yled[d]=y; y-=PITCH
y-=CROSS-PITCH
for d in POWER: yled[d]=y; y-=PITCH
for d,v in yled.items():
    layout[d]={'x':LEDX,'y':round(v,2),'rot':0,'layer':1}

# ---------- Q/R/RP 网表配对 ----------
def nets(c): return set(p['net'] for p in c['pins'] if p['net'])
leds=[c for c in comps if c['des'].startswith('LED')]
qs=[c for c in comps if c['des'].startswith('Q')]
rs=[c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps=[c for c in comps if c['des'].startswith('RP')]
usedq=set(); usedr=set(); pair={}
for led in leds:
    if led['des']=='LEDP1': continue
    ln=nets(led)
    candq=[q for q in qs if (nets(q)&ln) and q['des'] not in usedq]
    candv=[r for r in rs if '+VLED' in nets(r) and (nets(r)&ln) and r['des'] not in usedr]
    got=None
    for q in candq:
        oth=set(nets(q)-ln-{'GND'})
        candS=[r for r in rs if r['des'] not in usedr and (nets(r)&oth)
               and any('/B08' in x or x=='CLK' for x in nets(r))]
        for r in candv:
            for s in candS:
                if s['des']!=r['des']: got=(q,r,s); break
            if got: break
        if got: break
    if not got: print('!! 配对失败',led['des']); sys.exit(3)
    q,r,s=got; usedq.add(q['des']); usedr.add(r['des']); usedr.add(s['des'])
    pair[led['des']]=(q['des'],r['des'],s['des'])
assert not (set(q['des'] for q in qs)-usedq) and not (set(r['des'] for r in rs)-usedr)

QX=3535.0; RXV=3465.0; RXS=3605.0; RPX=3535.0
for led,(q,r,s) in pair.items():
    yy=yled[led]
    layout[q]={'x':QX,'y':round(yy,2),'rot':90,'layer':2}
    layout[r]={'x':RXV,'y':round(yy,2),'rot':90,'layer':2}
    layout[s]={'x':RXS,'y':round(yy,2),'rot':90,'layer':2}
layout['RP1']={'x':RPX,'y':round(yled['LEDP1'],2),'rot':90,'layer':2}

# ---------- 完整性 ----------
movable=[c['des'] for c in comps if not c['des'].startswith('J')]
assert set(layout)==set(movable), (set(movable)-set(layout), set(layout)-set(movable))
assert len(layout)==108
order=sorted(layout)
out={k:layout[k] for k in order}
json.dump(out,open(ROOT + r'\tools\B08_batch\plans\B08-2_FC1\layout.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(f'写入 layout.json: {len(out)} 条 (U26+LED21+Q20+R40+RP1)')

# 保存配对与列分配供report
meta=dict(col_chips={str(x):c for x,c in zip(COLS,COL_CHIPS)},
          led_order=DATA+CTRL+POWER, pair=pair, yled=yled,
          ideal={d:ideal(d) for d in [c['des'] for c in comps if c['des'].startswith('U')]})
json.dump(meta,open(ROOT + r'\tools\B08_batch\_work\b082_plan\meta.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
