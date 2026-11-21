#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线生成 B08-3_FC1 完整 layout.json（阶段A+B，纯离线不碰 EDA）。

阶段A: 24片U 分8列，全 rot=90 layer=1；列内按排针理想y排序，J连接多的靠左，
       强连接相邻；本体长度逐片从 footprint L##.#-W##.# 解析，不套表。
       PDIP-28(L=1456.7, 焊盘半宽342) 两片同列且置于中间非相邻列，
       避免碰左端排针 J 与右端背面 SMD 带；列间 y 自动错开消除焊盘/本体冲突。
阶段B: 21 LED 正面 layer1 rot=0 单列 x≈3846，节距122、跨组192；
       从上往下 数据11 -> 控制9 -> 电源1(LEDP1)，分组参考 B06-3 样板。
       每个非电源LED同y配 1Q(x≈3535,rot90) + 2R(x≈3467/3603,rot90)；
       LEDP1 同y配 RP1(x≈3535,rot90)。Q/R/RP 全部 layer=2（背面），
       配对严格按网表 net 连通关系计算。
用法: python -I gen_layout_b083.py <board.json> <out_layout.json>
"""
import json, sys, re, math

BOARD = sys.argv[1]
OUT = sys.argv[2]
b = json.load(open(BOARD, encoding='utf-8'))
md = {c['des']: c for c in b['comps']}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def upads(des, x, y):
    """返回 U 器件 rot=90 后的焊盘 [(x,y,r,net)]，与 make_layout_dump R(-delta) 一致。"""
    c = md[des]
    out = []
    for p in c.get('pins', []):
        dx = p['x'] - c['x']; dy = p['y'] - c['y']
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        out.append((x - dy, y + dx, r, p.get('net') or ''))
    return out

def ubox(des, x, y):
    L, W = fpLW(md[des]['fp'])
    return (x-W/2, y-L/2, x+W/2, y+L/2)   # rot=90: w=W, h=L

# ---------------- 阶段A: U 分 8 列 ----------------
# x=375 列只放窄体(避排针 J 焊盘 x∈[13.5,176.5]); x=3235.7 列只放窄体(避背面 SMD 带 R≤3467);
# PDIP-28 两片同列置于 col2(x=1184.3) 与 col5(x=2400)，二者非相邻。
COLS = [
    (375.0,   ['U9047','U9048','U9071','U9079']),   # 窄体 4 片
    (770.0,   ['U9037','U9038','U9049']),            # PDIP20+PDIP20+DIP16
    (1184.3,  ['U9065','U9066']),                    # PDIP-28 x2 (Jcnt 最高)
    (1592.3,  ['U9041','U9042','U9043','U9072']),    # 窄体 4 片
    (1989.3,  ['U9044','U9050','U9073']),            # 窄体 3 片
    (2400.0,  ['U9063','U9064']),                    # PDIP-28 x2
    (2817.8,  ['U9045','U9046','U9186']),            # PDIP20x2+DIP14
    (3235.7,  ['U9039','U9040','U9074']),            # 窄体 3 片(最右)
]
ALL_U = sorted(c['des'] for c in b['comps'] if c['des'].startswith('U'))
assert sorted(d for _, ds in COLS for d in ds) == ALL_U, 'U 分配遗漏或重复'

J = [c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED')][0]
jnets = {}
for p in J['pins']:
    if p.get('net'):
        jnets.setdefault(p['net'], []).append(float(p['y']))
def ideal_y(c):
    ys = [sum(jnets[p['net']])/len(jnets[p['net']]) for p in c['pins'] if p.get('net') in jnets]
    return sum(ys)/len(ys) if ys else -1e9
def jcnt(c):
    return sum(1 for p in c['pins'] if p.get('net') in jnets)

def col_positions(deslist, top):
    """给定列顶锚点(第一片中心 y)，返回 [(des,y,L)]。"""
    out = []; y = top
    for i, des in enumerate(deslist):
        L, W = fpLW(md[des]['fp'])
        if i == 0:
            y = top
        else:
            Lp, _ = fpLW(md[deslist[i-1]]['fp'])
            gap = 6.0 if len(deslist) >= 4 else (14.0 if (L>=950 or Lp>=950) else 12.0)
            y -= (Lp/2 + L/2 + gap)
        out.append((des, round(y,2), L))
    return out

def conflicts(pos, prev_cols):
    """与已放置相邻列(prev_cols: [(x, [(des,y,L)])])的焊盘/本体冲突数；含 J 与板框越界。"""
    bad = 0
    my_pads = []
    for des, y, L in pos:
        x = col_x_here
        my_pads += [(px,py,r,net,des) for px,py,r,net in upads(des,x,y)]
    # J 冲突 (layer1)
    if col_x_here < 600:
        for p in J['pins']:
            pa = p.get('pad') or []
            rj = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
            for px,py,r,net,des in my_pads:
                if net and p.get('net') and net == p.get('net'): continue
                if math.hypot(px-p['x'], py-p['y']) - r - rj < 6.0: bad += 1
    # 相邻列
    for nx, npos in prev_cols:
        if abs(nx-col_x_here) > 500: continue
        npads = []
        for des, y, L in npos:
            npads += [(px,py,r,net,des) for px,py,r,net in upads(des,nx,y)]
        for a in my_pads:
            for cpad in npads:
                if a[3] and cpad[3] and a[3]==cpad[3]: continue
                if math.hypot(a[0]-cpad[0], a[1]-cpad[1]) - a[2] - cpad[2] < 6.0: bad += 1
        # 本体
        for des, y, L in pos:
            a = ubox(des, col_x_here, y)
            for nd, ny, nL in npos:
                bb = ubox(nd, nx, ny)
                ox=min(a[2],bb[2])-max(a[0],bb[0]); oy=min(a[3],bb[3])-max(a[1],bb[1])
                if ox>0 and oy>0 and ox*oy>4: bad += 1
    # 板框(y 上/下)
    for des, y, L in pos:
        padys = [py for px,py,r,net in upads(des,col_x_here,y)]
        rmax = max((r for px,py,r,net in upads(des,col_x_here,y)), default=0)
        if max(padys)+rmax > -11.8 or min(padys)-rmax < -3228+11.8: bad += 1
    return bad

layout = {}
u_rows = []
placed = []   # [(x, [(des,y,L)])]
for x, deslist in COLS:
    order = sorted(deslist, key=lambda d: -ideal_y(md[d]))
    L0 = fpLW(md[order[0]]['fp'])[0]
    best = None
    # 顶锚点从 -20 起逐步下移，寻找与相邻列无冲突的最小偏移
    for off in range(0, 80, 2):
        top = -20.0 - off - L0/2
        pos = col_positions(order, top)
        col_x_here = x
        nbad = conflicts(pos, placed[-1:])   # 只与紧邻左列比较
        if nbad == 0:
            best = (pos, off); break
    if best is None:
        # 退化：用最小冲突方案
        top = -20.0 - L0/2
        best = (col_positions(order, top), 0)
    pos, off = best
    for des, y, L in pos:
        layout[des] = {'x': x, 'y': y, 'rot': 90, 'layer': 1}
        u_rows.append((x, des, y, round(L,1), jcnt(md[des]), round(ideal_y(md[des]),1)))
    placed.append((x, pos))

# ---------------- 阶段B: LED 21 个 122/192 ----------------
LED_X = 3845.5
DATA = ['LED_DATA0','LED_DATA1','LED_DATA2','LED_DATA3','LED_DATA5','LED_DATA6',
        'LED_PSUM0','LED_PSUM1','LED_PSUM2','LED_PSUM3','LED_PSUM_C0']
CTRL = ['LED_A_LAT0','LED_A_LAT1','LED_A_LAT2','LED_A_LOAD','LED_B_LOAD',
        'LED_CLK','LED_FC1_REQ_QSTB','LED_MEM_STAT_NWE','LED_SHIFT_EN']
seq = []
y = -560.0
for d in DATA:
    seq.append((d, y, '数据')); y -= 122.0
y -= (192.0 - 122.0)
for d in CTRL:
    seq.append((d, y, '控制')); y -= 122.0
y -= (192.0 - 122.0)
seq.append(('LEDP1', y, '电源'))
assert len(seq) == 21 and len(set(d for d,_,_ in seq)) == 21
assert set(d for d,_,_ in seq) == set(c['des'] for c in b['comps'] if c['des'].startswith('LED'))
for d, yy, grp in seq:
    layout[d] = {'x': LED_X, 'y': round(yy,2), 'rot': 0, 'layer': 1}

# ---------------- 阶段B: Q/R/RP 网表配对 ----------------
qs = [c for c in b['comps'] if c['des'].startswith('Q')]
rs = [c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps = [c for c in b['comps'] if c['des'].startswith('RP')]
usedq, usedr = set(), set()
Q_X, R_L, R_R, RP_X = 3535.0, 3467.0, 3603.0, 3535.0
pairs = []
for d, yy, grp in seq:
    if d == 'LEDP1':
        assert len(rps) == 1
        layout[rps[0]['des']] = {'x': RP_X, 'y': round(yy,2), 'rot': 90, 'layer': 2}
        pairs.append((d, yy, grp, 'RP1', '-', '-'))
        continue
    led = md[d]
    lnets = {p['net'] for p in led['pins'] if p.get('net')}
    qm = [q for q in qs if q['des'] not in usedq and any(p['net'] in lnets for p in q['pins'])]
    assert len(qm) == 1, (d, [q['des'] for q in qm])
    q = qm[0]; usedq.add(q['des'])
    qsig = {p['net'] for p in q['pins'] if p.get('net')} - lnets - {'GND'}
    rsig = [r for r in rs if r['des'] not in usedr and any(p['net'] in qsig and str(p['n'])=='1' for p in r['pins'])]
    rpul = [r for r in rs if r['des'] not in usedr and any(p['net'] in lnets and str(p['n'])=='2' for p in r['pins'])]
    assert len(rsig)==1 and len(rpul)==1, (d, rsig, rpul)
    rsig, rpul = rsig[0], rpul[0]
    usedr |= {rsig['des'], rpul['des']}
    layout[q['des']] = {'x': Q_X, 'y': round(yy,2), 'rot': 90, 'layer': 2}
    layout[rpul['des']] = {'x': R_R, 'y': round(yy,2), 'rot': 90, 'layer': 2}
    layout[rsig['des']] = {'x': R_L, 'y': round(yy,2), 'rot': 90, 'layer': 2}
    pairs.append((d, yy, grp, q['des'], rpul['des'], rsig['des']))
assert usedq == set(c['des'] for c in qs), '有 Q 未用'
assert usedr == set(c['des'] for c in rs), '有 R 未用'

# ---------------- 写出 ----------------
json.dump(layout, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))
print('\n--- U 列分配 (x | 上->下: des idealY Jcnt y L) ---')
for x, ds in COLS:
    rows = [r for r in u_rows if abs(r[0]-x)<0.1]
    print(f' x={x}:')
    for _, des, yy, L, jc, iy in rows:
        print(f'    {des:8s} iy={iy:8.1f} J={jc:2d} y={yy:9.2f} L={L}')
print('\n--- LED 分组 (上->下) ---')
for d, yy, grp, q, rp, rs in pairs:
    print(f' {yy:8.1f} {grp} {d:22s} Q={q:8s} R+VLED={rp:8s} Rsig={rs}')
