#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""装箱求解: 25片U分到7列(x1900空出), 每列y总长+间隙<=可用; 列内按理想y排序; 输出layout。"""
import json, re, math, collections, random, sys

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
BY0, BY1 = -3228.3465, 0.0
EDGE = 11.8
AVAIL = (BY1-EDGE)-(BY0+EDGE)   # 3204.75

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800,254)

info = {}
for d,c in comps.items():
    if not d.startswith('U'): continue
    L,W = fpLW(c['fp']); rot=int(c.get('rot',0))%180
    hy = L/2 if rot==90 else W/2
    hx = W/2 if rot==90 else L/2
    po = [(p['x']-c['x'], p['y']-c['y'],
           max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5,
           p['net'] or '') for p in c['pins']]
    hw = max(abs(a)+r for a,b,r,n in po)
    vh = max(abs(b)+r for a,b,r,n in po)
    info[d] = dict(x=float(c['x']), y=float(c['y']), rot=int(c.get('rot',0)), layer=c.get('layer',1),
                   L=L, W=W, hy=hy, hx=hx, hw=hw, vh=vh,
                   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP),
                   po=po)
chips = list(info)

j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
    ns = info[d]['nets'] & set(net_y)
    info[d]['npin'] = len(ns)
    info[d]['ideal'] = sum(net_y[n] for n in ns)/len(ns) if ns else info[d]['y']

# 7列: x1900 空出; U8140(rot0宽体)放到最右列3078
COLS = [450,865,1265,1668,2085,2513,3078]
GAP = 8.0

def col_len(col):
    if len(col)<=1: return info[col[0]]['hy']*2 if col else 0
    top,bot = col[0],col[-1]  # 已按ideal排序
    span = info[top]['hy']+info[bot]['hy'] + sum(2*info[col[i]]['hy'] for i in range(1,len(col)-1))
    return span + GAP*(len(col)-1)

def fits(col):
    if not col: return True
    top,bot = col[0],col[-1]
    need = info[top]['hy']+info[bot]['hy'] + sum(2*info[col[i]]['hy'] for i in range(1,len(col)-1)) + GAP*(len(col)-1)
    return need + top_clear + bot_clear <= AVAIL + 1e-6

# 顶/底焊盘留白(vh最大~700). 保守用每列实际的vh
def need_h(col):
    if not col: return 0
    top,bot=col[0],col[-1]
    span = info[top]['hy']+info[bot]['hy'] + sum(2*info[col[i]]['hy'] for i in range(1,len(col)-1)) + GAP*(len(col)-1)
    return span + info[top]['vh'] + info[bot]['vh']

# 初始: 固定U8140/U8132/U8133在3078; 其余按LPT
assign = {x:[] for x in COLS}
assign[3078] = ['U8132','U8133','U8140']
rest = [d for d in chips if d not in assign[3078]]
# 按 (L降序) 分到负载最小列
rest.sort(key=lambda d:-info[d]['L'])
for d in rest:
    # 选放入后 need_h 最小且不超AVAIL的列
    best_x=None; best_h=None
    for x in COLS:
        trial = assign[x]+[d]
        trial.sort(key=lambda dd:-info[dd]['ideal'])
        nh = need_h(trial)
        if nh > AVAIL+1e-6: continue
        if best_h is None or nh<best_h: best_h=nh; best_x=x
    if best_x is None:
        print(f'LPT无法放入 {d} L={info[d]["L"]:.0f}'); sys.exit(1)
    assign[best_x].append(d)

print('=== LPT初始分配 ===')
for x in COLS:
    print(f' x={x}: need_h={need_h(assign[x]):.0f} '+' '.join(assign[x]))

# 检查所有列
bad = [x for x in COLS if need_h(assign[x])>AVAIL+1e-6]
print('超载列:', bad)

# 排布 y: 每列按ideal排序, 间隙GAP, 顶部贴近板顶(居中)
def place(assign):
    P={}
    for x in COLS:
        col = sorted(assign[x], key=lambda d:-info[d]['ideal'])
        if not col: continue
        ys={}
        y=0.0
        for i,d in enumerate(col):
            if i>0: y -= info[col[i-1]]['hy']+info[d]['hy']+GAP
            ys[d]=y
        top,bot=col[0],col[-1]
        topabs = ys[top]; botabs=ys[bot]
        # 平移使顶焊盘=BY1-EDGE-8 (留8余量)
        anchor = (BY1-EDGE-8) - info[top]['vh']
        for d in col: P[d]=(x, ys[d]+anchor)
    return P

P = place(assign)

# 精确违规检查(复刻strict_check): 本体同层重叠>4 / 焊盘不同网络<6 / 越界
def violations(det=False):
    v=0; D=[]
    for d in chips:
        x,y=P[d]
        if x-info[d]['hw']<0+EDGE-0.01 or x+info[d]['hw']>3937-EDGE+0.01 or \
           y-info[d]['vh']<BY0+EDGE-0.01 or y+info[d]['vh']>BY1-EDGE+0.01:
            v+=1; D.append((d,'edge'))
    for i in range(len(chips)):
        a=chips[i]; xa,ya=P[a]
        for k in range(i+1,len(chips)):
            b=chips[k]; xb,yb=P[b]
            dx=abs(xb-xa); dy=abs(yb-ya)
            if dx<info[a]['hx']+info[b]['hx'] and dy<info[a]['hy']+info[b]['hy'] and \
               (info[a]['hx']+info[b]['hx']-dx)*(info[a]['hy']+info[b]['hy']-dy)>4:
                v+=1; D.append((a,b,'body',round((info[a]['hx']+info[b]['hx']-dx)*(info[a]['hy']+info[b]['hy']-dy))))
                continue
            if dx>info[a]['hw']+info[b]['hw']+6 or dy>info[a]['vh']+info[b]['vh']+6: continue
            if info[a]['nets']&info[b]['nets']: continue
            hit=False
            for ax,ay,ar,an in info[a]['po']:
                for bx,by,br,bn in info[b]['po']:
                    if an and bn and an==bn: continue
                    if (xa+ax-xb-bx)**2+(ya+ay-yb-by)**2 < (ar+br+6)**2:
                        hit=True;break
                if hit:break
            if hit: v+=1; D.append((a,b,'pad'))
    return (v,D) if det else v

print('违规数=', violations())
for dd in violations(True)[1][:20]: print('  ',dd)

# 输出
out={}
for d in chips:
    out[d]=dict(x=round(P[d][0],1), y=round(P[d][1],1), rot=info[d]['rot'], layer=info[d]['layer'])
json.dump(out, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出',OUT)
# 列间隙报告
print('=== 每列相邻本体间隙 ===')
for x in COLS:
    col=sorted(assign[x], key=lambda d:-P[d][1])
    seg=[]
    for a,b in zip(col,col[1:]):
        gap=abs(P[b][1]-P[a][1])-(info[a]['hy']+info[b]['hy'])
        seg.append(f'{a}/{b}={gap:.1f}')
    print(f' x={x}: '+' '.join(seg))
