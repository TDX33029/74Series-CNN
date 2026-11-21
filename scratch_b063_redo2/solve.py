#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做布局求解器（纯离线）。
目标: 31片U全部x<=3200(实际<=3190以保TH-SMD间隙), 同层间隙0/越界0/本体0/异层TH-SMD真实重叠0,
列内相邻本体间隙>=8mil(目标), 固定对象不动。
方法: 9列确定性列x + 相位错开 + 模拟退火(分配/排序/相位)。
"""
import json, random, math, re, sys
from collections import defaultdict

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-3_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG = ROOT + '/scratch_b063_redo2/solve_debug.json'

b = json.load(open(BOARD, encoding='utf-8'))
comps = [c for c in b['comps'] if c.get('des')]
C = {c['des']: c for c in comps}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

# 板框
outline = None
for o in b.get('outline', []):
    if o.get('polygon') and o['polygon'][0] == 'R':
        outline = [float(x) for x in o['polygon'][1:]]
X0, YT, W, H = outline
X1 = X0 + W
Y0, Y1 = -H, 0.0
EDGE = 11.8
CLEAR = 6.0
THSMD_MIN = 25.0

# 固定对象焊盘(LED/Q/R/RP/J)——不参与布局，仅用于约束检查
fixed_pads = []  # (x,y,r,net,des,layer)
for c in comps:
    if c['des'].startswith('U'):
        continue
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        fixed_pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
smd_pads = [p for p in fixed_pads if p[5] == 2 and p[4].startswith(('Q','R'))]

# U 数据预处理
des_list = sorted([c['des'] for c in comps if c['des'].startswith('U')])
N = len(des_list)
pads_rel = {}    # des -> [(dx,dy,r,net)]
half = {}        # des -> body半长(y向, rot=90)
pup = {}         # des -> 顶部焊盘外沿(相对中心,+向0)
pdn = {}         # des -> 底部焊盘外沿
ideal = {}       # des -> 排针理想y
jn = {}          # des -> 连接排针网络数
typ = {}         # des -> footprint类别
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}

J = next(c for c in comps if c['des'].startswith('J') and not c['des'].startswith('LED'))
net_y = defaultdict(list)
for p in J['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        net_y[p['net']].append(float(p['y']))
net_y = {n: sum(v)/len(v) for n, v in net_y.items()}

for d in des_list:
    c = C[d]
    L, Wd = fpLW(c.get('fp'))
    half[d] = L/2
    rel = []
    pu = pd = 0.0
    for p in c['pins']:
        dx = float(p['x']) - c['x']
        dy = float(p['y']) - c['y']
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        rel.append((dx, dy, r, p.get('net') or ''))
        pu = max(pu, dy + r)
        pd = max(pd, -dy + r)
    pads_rel[d] = rel
    pup[d], pdn[d] = pu, pd
    jn_ = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    jn[d] = len(jn_)
    ideal[d] = sum(net_y[n] for n in jn_)/len(jn_) if jn_ else None
    typ[d] = c['fp']

# 共享网络(用于软目标)
uset = {d: set(p[3] for p in pads_rel[d] if p[3] and p[3].upper() not in SKIP) for d in des_list}
SHARE = [[0]*N for _ in range(N)]
for i in range(N):
    for j in range(i+1, N):
        s = len(uset[des_list[i]] & uset[des_list[j]])
        SHARE[i][j] = SHARE[j][i] = s

# 列配置: 9列。列x由 XLEFT + 累积间距给出；间距可在 search 中微调
SIZES = [3,4,3,4,3,4,3,4,3]
NCOL = len(SIZES)
# 基准列x: 左端290, 右端3160 => 总间距2870/8=358.75
BASE_LEFT = 290.0
BASE_DX = (3160.0 - 290.0)/8.0

def colx_list(dx=None):
    dxv = BASE_DX if dx is None else dx
    return [BASE_LEFT + i*dxv for i in range(NCOL)]

# ---- 约束检查(与 strict_check_all 一致) ----
def evaluate(cols, colx, detail=False):
    """cols: list of list of des(按从上到下顺序). 返回 (obj, info)"""
    ypos = {}
    gap_info = []
    xpos = {}
    for ci, seq in enumerate(cols):
        n = len(seq)
        base = 0.0
        for k, d in enumerate(seq):
            base += half[d]
        # 列内间隙: 目标 TARGET_GAP；总高约束
        TARGET = 10.0
        need = base + (n-1)*TARGET + pup[seq[0]] + pdn[seq[-1]]
        avail = (Y1 - Y0) - 2*EDGE
        # 若超界则缩小gap
        g = TARGET
        if n > 1 and need > avail:
            g = (avail - base - pup[seq[0]] - pdn[seq[-1]])/(n-1)
        gap_info.append(g)
        off = -55.0 if n == 3 else 0.0
        y = Y1 - EDGE - pup[seq[0]] + off
        for k, d in enumerate(seq):
            if k > 0:
                y -= (half[seq[k-1]] + half[d] + g)
            ypos[d] = y
            xpos[d] = colx[ci]
    # 生成所有U焊盘绝对坐标
    upads = []
    for d in des_list:
        x, y = xpos[d], ypos[d]
        for (dx, dy, r, net) in pads_rel[d]:
            upads.append((x+dx, y+dy, r, net, d, 1))
    viol_same = 0; viol_bound = 0; viol_body = 0; viol_th = 0
    min_th = 1e9; min_same = 1e9
    # 同层间隙: U-U + U-固定(layer1)
    all_layer1 = upads + [p for p in fixed_pads if p[5] == 1]
    M = len(all_layer1)
    for i in range(M):
        x1,y1,r1,n1,d1,l1 = all_layer1[i]
        for j in range(i+1, M):
            x2,y2,r2,n2,d2,l2 = all_layer1[j]
            if d1 == d2 or l1 != l2: continue
            if n1 and n2 and n1 == n2: continue
            gap = math.hypot(x1-x2, y1-y2) - r1 - r2
            if gap < min_same: min_same = gap
            if gap < CLEAR: viol_same += 1
    # 越界
    for x,y,r,net,des,lay in upads:
        if x-r < X0+EDGE or x+r > X1-EDGE or y-r < Y0+EDGE or y+r > Y1-EDGE:
            viol_bound += 1
    # 本体: U-U同层
    ubody = {d: (xpos[d]-fpLW(typ[d])[1]/2, ypos[d]-half[d],
                 xpos[d]+fpLW(typ[d])[1]/2, ypos[d]+half[d]) for d in des_list}
    ds = des_list
    for i in range(N):
        a = ubody[ds[i]]
        for j in range(i+1, N):
            bb = ubody[ds[j]]
            ox = min(a[2],bb[2]) - max(a[0],bb[0])
            oy = min(a[3],bb[3]) - max(a[1],bb[1])
            if ox > 0 and oy > 0 and ox*oy > 4: viol_body += 1
    # TH-SMD
    for a in upads:
        for bb in smd_pads:
            if a[3] and bb[3] and a[3] == bb[3]: continue
            g = math.hypot(a[0]-bb[0], a[1]-bb[1]) - a[2] - bb[2]
            if g < min_th: min_th = g
            if g < 0: viol_th += 1
    # 目标
    hard = viol_same*400 + viol_bound*400 + viol_body*400 + viol_th*2000
    gmin = min(gap_info)
    gap_score = 0.0
    for g in gap_info:
        if g >= 9: gap_score += 60
        elif g >= 8: gap_score += 50
        elif g >= 6: gap_score += 25
        elif g >= 4: gap_score += 5
        else: gap_score -= 100*(4-g)
    align = 0.0
    for d in des_list:
        if ideal[d] is not None:
            align -= 0.01*abs(ypos[d]-ideal[d])
        align += 0.05*jn[d]*(NCOL-1-des_list.index(d)%NCOL)  # 弱靠左偏好(占位)
    # 强连接靠近
    for i in range(N):
        for j in range(i+1, N):
            s = SHARE[i][j]
            if s:
                ci = next(k for k,seq in enumerate(cols) if des_list[i] in seq)
                cj = next(k for k,seq in enumerate(cols) if des_list[j] in seq)
                align -= 0.005*s*(abs(ci-cj)*30 + abs(ypos[des_list[i]]-ypos[des_list[j]])*0.02)
    thscore = 0.0
    if min_th < THSMD_MIN: thscore = -(THSMD_MIN-min_th)*3
    obj = -hard + gap_score + align + thscore
    if detail:
        return obj, dict(viol_same=viol_same, viol_bound=viol_bound, viol_body=viol_body,
                         viol_th=viol_th, min_th=min_th, min_same=min_same,
                         gaps=[round(g,2) for g in gap_info], hard=hard)
    return obj

def random_state():
    perm = list(range(N)); random.shuffle(perm)
    cols = []; p = 0
    for s in SIZES:
        seq = sorted(perm[p:p+s], key=lambda i: -(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
        cols.append(seq); p += s
    return cols

def mutate(cols):
    cols = [list(c) for c in cols]
    r = random.random()
    if r < 0.55:
        a, bb = random.sample(range(NCOL), 2)
        ia = random.randrange(len(cols[a])); ib = random.randrange(len(cols[bb]))
        cols[a][ia], cols[bb][ib] = cols[bb][ib], cols[a][ia]
        for c in (a, bb):
            cols[c].sort(key=lambda i: -(ideal[des_list[i]] if ideal[des_list[i]] is not None else -99999))
    elif r < 0.8:
        a = random.randrange(NCOL)
        i, j = random.sample(range(len(cols[a])), 2)
        cols[a][i], cols[a][j] = cols[a][j], cols[a][i]
    else:
        a = random.randrange(NCOL); cols[a].reverse()
    return cols

def anneal(iters, colx, seed):
    random.seed(seed)
    st = random_state(); cur = evaluate(st, colx)
    best = cur; bestst = [list(c) for c in st]
    T0, T1 = 500.0, 0.1
    for it in range(iters):
        T = T0*(T1/T0)**(it/iters)
        ns = mutate(st); ne = evaluate(ns, colx)
        if ne >= cur or random.random() < math.exp((ne-cur)/T):
            st = ns; cur = ne
            if cur > best: best = cur; bestst = [list(c) for c in st]
    return best, bestst

def main():
    best_obj = -1e18; best_cols = None
    for dx in [BASE_DX - 2, BASE_DX - 1, BASE_DX, BASE_DX + 1, BASE_DX + 2]:
        cx = colx_list(dx)
        for run in range(6):
            s, st = anneal(60000, cx, seed=run*100 + int(dx*10))
            if s > best_obj:
                best_obj = s; best_cols = st; best_cx = cx
            o, info = evaluate(st, cx, detail=True)
            print(f'dx={dx:.2f} run{run} obj={s:.1f} hard={info["hard"]:.0f} '
                  f'V={info["viol_same"]},{info["viol_bound"]},{info["viol_body"]},{info["viol_th"]} '
                  f'minTH={info["min_th"]:.1f} gaps={info["gaps"]}', flush=True)
    o, info = evaluate(best_cols, best_cx, detail=True)
    print('\n=== BEST ===', 'obj', round(best_obj,1), info)
    # 还原坐标(需要重算y)
    layout = {}
    colx = best_cx
    for ci, seq in enumerate(best_cols):
        n = len(seq); base = sum(half[d] for d in seq)
        TARGET = 10.0
        need = base + (n-1)*TARGET + pup[seq[0]] + pdn[seq[-1]]
        avail = (Y1-Y0) - 2*EDGE
        g = TARGET if need <= avail else (avail - base - pup[seq[0]] - pdn[seq[-1]])/(n-1)
        off = -55.0 if n == 3 else 0.0
        y = Y1 - EDGE - pup[seq[0]] + off
        for k, d in enumerate(seq):
            if k > 0: y -= (half[seq[k-1]] + half[d] + g)
            layout[d] = {'x': round(colx[ci],2), 'y': round(y,2), 'rot': 90, 'layer': 1}
    json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'obj': best_obj, 'info': info,
               'cols': [[des_list[i] for i in c] for c in best_cols],
               'colx': best_cx}, open(DBG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', OUT)

if __name__ == '__main__': main()
