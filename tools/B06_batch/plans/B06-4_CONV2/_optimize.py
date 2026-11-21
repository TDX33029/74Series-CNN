#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-4_CONV2 离线布局优化器（纯几何，不碰 EDA）。
保持实测 8 列；修复同列本体间隙(目标>=8,满员>=6,绝不0)；排针理想y排序；
连接多的靠左；强连接尽量近。硬约束用本体矩形 + 焊盘矩形间隙(>=6) + 板框。
"""
import json, re, math, collections, random, copy, sys

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}

SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
def norm(n): return (n or '').upper()

# 板框
BY_TOP, BY_BOT = 0.0, -3228.3465
EDGE = 11.8
YMAX = BY_TOP - EDGE      # -11.8
YMIN = BY_BOT + EDGE      # -3216.55

# 实测列
COLS = [450, 865, 1265, 1668, 1900, 2085, 2513, 3078]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800, 254)

# 逐片参数
info = {}
for d, c in comps.items():
    if not d.startswith('U'): continue
    L, W = fpLW(c['fp']); rot = abs(c.get('rot', 0)) % 180
    # y 方向半本体长 / 半宽
    hy = (L/2 if rot == 90 else W/2)
    hx = (W/2 if rot == 90 else L/2)
    hwx = [abs(p['x']-c['x']) + (max(p['pad'][1], p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5) for p in c['pins']]
    hwy = [abs(p['y']-c['y']) + (max(p['pad'][1], p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5) for p in c['pins']]
    hw = max(hwx); vh = max(hwy)
    pinoff = [(p['x']-c['x'], p['y']-c['y'],
               (max(p['pad'][1], p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5),
               p['net'] or '') for p in c['pins']]
    info[d] = dict(x=c['x'], y=c['y'], rot=c.get('rot', 0), layer=c.get('layer', 1),
                   L=L, W=W, hy=hy, hx=hx, hw=hw, vh=vh, full_y=2*hy,
                   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP),
                   pinoff=pinoff)
chips = list(info)
# 原板冲突基线(用于确认跨列关系本身OK)
_orig_ys = {d: info[d]['y'] for d in info}
_orig_xof = {d: info[d]['x'] for d in info}

# U8148 从超载列 x2513 移入窄列 x1900: 旋转 rot=90->0 缩短 y 占用,与 U8140 同方向
_d = 'U8148'
info[_d]['rot'] = 0
info[_d]['hy'] = info[_d]['W']/2
info[_d]['hx'] = info[_d]['L']/2
info[_d]['full_y'] = 2*info[_d]['hy']
info[_d]['pinoff'] = [(-dy, dx, r, net) for (dx, dy, r, net) in info[_d]['pinoff']]
info[_d]['hw'] = max(abs(a)+r for a, b, r, net in info[_d]['pinoff'])
info[_d]['vh'] = max(abs(b)+r for a, b, r, net in info[_d]['pinoff'])
print(f'U8148 rot改0: hy={info[_d]["hy"]:.0f} hx={info[_d]["hx"]:.0f} hw={info[_d]["hw"]:.0f} vh={info[_d]["vh"]:.0f}')

# 排针网络 y
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n, v in net_y.items()}
for d in chips:
    ns = info[d]['nets'] & set(net_y)
    info[d]['npin'] = len(ns)
    info[d]['ideal'] = (sum(net_y[n] for n in ns)/len(ns)) if ns else info[d]['y']  # 无J连接用原y作参考
    info[d]['hasJ'] = bool(ns)

# 芯片间连接权重
uw = collections.Counter(); net2u = collections.defaultdict(set)
for d in chips:
    for n in info[d]['nets']:
        net2u[n].add(d)
for n, us in net2u.items():
    us = sorted(us)
    for i in range(len(us)):
        for k in range(i+1, len(us)):
            uw[(us[i], us[k])] += 1

TARGET_GAP = 12.0
MIN_GAP = 6.0        # 满员列下限(绝不0)
HARD_MIN = 6.5       # 焊盘逐点间隙硬下限(留0.5mil余量给strict_check的6.0无容差)

def place(order, gap):
    """按 order 从上到下排布，返回 {d:y}；gap<=0 视为不可行。"""
    if not order: return {}
    ys = {}; y = 0.0
    for i, d in enumerate(order):
        if i > 0:
            y -= info[order[i-1]]['hy'] + info[d]['hy'] + gap
        ys[d] = y
    # 整体平移到板内并尽量贴合 ref
    if gap < MIN_GAP - 1e-6:
        return None
    top, bot = order[0], order[-1]
    span = ys[top] - ys[bot]   # >=0
    hi = YMAX - info[top]['vh']                 # 顶片中心上限
    lo = YMIN + info[bot]['vh'] + span          # 顶片中心下限
    if lo > hi + 1e-6:
        return None
    # 以 ref 加权求最佳顶部锚点
    wsum = 0.0; acc = 0.0
    for d in order:
        w = 1
        acc += w * (info[d]['y'] - ys[d]); wsum += w   # 锚定原板y, 保留跨列错开关系
    anchor = acc / wsum
    anchor = min(hi, max(lo, anchor))
    return {d: ys[d] + anchor for d in order}

def gap_for(order):
    n = len(order)
    if n <= 1: return TARGET_GAP
    top, bot = order[0], order[-1]
    avail = (YMAX - info[top]['vh']) - (YMIN + info[bot]['vh'])
    need0 = sum(info[d]['full_y'] for d in order) - info[top]['hy'] - info[bot]['hy']
    g = (avail - need0) / (n-1)
    return min(TARGET_GAP, g)

# 本体矩形重叠 + 逐焊盘真实间隙(精确, 复刻 strict_check 判据)
def exact_conflict(ys, xof, debug=False):
    items = [(d, xof[d], ys[d], info[d]['hx'], info[d]['hy'], info[d]['hw'], info[d]['pinoff'], info[d]['nets']) for d in ys]
    bad = []
    for i in range(len(items)):
        di, xi, yi, hxi, hyi, hwi, pofi, ni = items[i]
        for k in range(i+1, len(items)):
            dj, xj, yj, hxj, hyj, hwj, pofj, nj = items[k]
            # 本体矩形重叠 >4
            ox = min(xi+hxi, xj+hxj) - max(xi-hxi, xj-hxj)
            oy = min(yi+hyi, yj+hyj) - max(yi-hyi, yj-hyj)
            if ox > 0 and oy > 0 and ox*oy > 4:
                bad.append((di, dj, 'body', round(ox*oy))); continue
            # 焊盘: x 方向剪枝 + 逐焊盘中心距
            if abs(xi-xj) > hwi+hwj+HARD_MIN: continue
            if ni & nj: continue
            hit = False
            for ax, ay, ar, anet in pofi:
                for bx, by, br, bnet in pofj:
                    if anet and bnet and anet == bnet: continue
                    ddx = (xi+ax)-(xj+bx); ddy = (yi+ay)-(yj+by)
                    lim = ar+br+HARD_MIN
                    if ddx*ddx + ddy*ddy < lim*lim:
                        hit = True; break
                if hit: break
            if hit: bad.append((di, dj, 'pad', 0))
    if debug and bad:
        for b in bad[:30]: print('   CONFLICT', b)
    return len(bad)

def soft_cost(assign, ys, xof):
    c = 0.0
    for d in chips:
        w = 3 if info[d]['hasJ'] else 1
        c += abs(ys[d]-info[d]['ideal']) * info[d]['npin'] * w * 1.0
        c += info[d]['npin'] * xof[d] * 0.35          # 连接多靠左
    for (a, b), n in uw.items():
        if n >= 4:
            c += (abs(xof[a]-xof[b]) + abs(ys[a]-ys[b])) * n * 1.2
    for x in COLS:
        o = assign[x]
        if len(o) > 1:
            g = gap_for(o)
            c += max(0, 9-g) * 300 * len(o)            # 间隙<9 惩罚
    return c

CONFLICT_W = 300000.0
def cost(assign, ys, xof):
    return soft_cost(assign, ys, xof) + exact_conflict(ys, xof) * CONFLICT_W

def conflict_pairs(ys, xof):
    items = [(d, xof[d], ys[d], info[d]['hx'], info[d]['hy'], info[d]['hw'], info[d]['pinoff'], info[d]['nets']) for d in ys]
    bad = []
    for i in range(len(items)):
        di, xi, yi, hxi, hyi, hwi, pofi, ni = items[i]
        for k in range(i+1, len(items)):
            dj, xj, yj, hxj, hyj, hwj, pofj, nj = items[k]
            ox = min(xi+hxi, xj+hxj)-max(xi-hxi, xj-hxj)
            oy = min(yi+hyi, yj+hyj)-max(yi-hyi, yj-hyj)
            if ox > 0 and oy > 0 and ox*oy > 4:
                bad.append((di, dj)); continue
            if abs(xi-xj) > hwi+hwj+HARD_MIN: continue
            if ni & nj: continue
            hit = False
            for ax, ay, ar, anet in pofi:
                for bx, by, br, bnet in pofj:
                    if anet and bnet and anet == bnet: continue
                    ddx = (xi+ax)-(xj+bx); ddy = (yi+ay)-(yj+by)
                    lim = ar+br+HARD_MIN
                    if ddx*ddx+ddy*ddy < lim*lim: hit = True; break
                if hit: break
            if hit: bad.append((di, dj))
    return bad

def greedy_fix(assign, ys, xof, rounds=600):
    """整列 y 平移 + 单片跨列移动, 直到 0 冲突或无法改善。"""
    cur_a, cur_y, cur_x = assign, dict(ys), dict(xof)
    off = {x: 0.0 for x in COLS}
    def valid(ny):
        for d, y in ny.items():
            if y + info[d]['vh'] > YMAX + 1e-6 or y - info[d]['vh'] < YMIN - 1e-6:
                return False
        return True
    for r in range(rounds):
        pairs = conflict_pairs(cur_y, cur_x)
        nc = len(pairs)
        if nc == 0: break
        cands = []
        # 操作A: 整列 y 平移(不改变列内间隙/分配)
        for x in COLS:
            for step in (12, -12, 24, -24, 48, -48, 96, -96, 160, -160, 240, -240):
                no = dict(off); no[x] += step
                ny = {d: cur_y[d] + no[cur_x[d]] for d in cur_y}
                if not valid(ny): continue
                nnc = exact_conflict(ny, cur_x)
                if nnc < nc:
                    val = nnc*100000 + soft_cost(cur_a, ny, cur_x)
                    cands.append((val, cur_a, ny, cur_x, no, nnc, f'列x{x}平移{step}'))
        # 操作B: 单片跨列移动
        for a, b in pairs:
            for d in (a, b):
                src = cur_x[d]
                if len(cur_a[src]) <= 1: continue
                for tgt in COLS:
                    if tgt == src: continue
                    for pos in range(len(cur_a[tgt])+1):
                        new = copy.deepcopy(cur_a)
                        new[src].remove(d); new[tgt].insert(pos, d)
                        nys, nxof, ok = build(new)
                        if not ok: continue
                        nnc = exact_conflict(nys, nxof)
                        if nnc < nc:
                            val = nnc*100000 + soft_cost(new, nys, nxof)
                            cands.append((val, new, nys, nxof, {x:0.0 for x in COLS}, nnc, f'{d}->{tgt}'))
        if not cands:
            print(f'  [fix] 轮{r}: 冲突={nc} 已无单步改善'); break
        cands.sort(key=lambda t: t[0])
        _, cur_a, cur_y, cur_x, off, nnc, desc = cands[0]
        if r < 6 or nnc == 0:
            print(f'  [fix] 轮{r} {desc}: 冲突 {nc}->{nnc}')
    return cur_a, cur_y, cur_x

# ---- 初始分配: 最小改动修复超载列 ----
# x=2513 4片总长3331>板内3216, 物理超载; 移出最长片U8148到专属列x=1900(U8140旁, rot=0宽体需独立空间)
assign = {x: [] for x in COLS}
for d in chips:
    assign[round(info[d]['x'])].append(d)
# U8148 rot改0 后留在原列x2513即可解除超载, 列分配完全不变
moves = 0
print('列分配保持原板不变; U8148 rot 90->0 解除 x2513 超载')

def build(assign):
    """返回 (ys, xof, ok)。冲突不在此拒绝，交给 cost 惩罚。"""
    ys = {}; xof = {}
    for x in COLS:
        o = sorted(assign[x], key=lambda d:-info[d]['y'])   # 保持原y顺序, 保留跨列错开关系
        g = gap_for(o)
        r = place(o, g)
        if r is None: return None, None, False
        ys.update(r)
        for d in o: xof[d] = x
    return ys, xof, True

ys, xof, ok = build(assign)
if not ok:
    print('FATAL place 失败'); sys.exit(2)
best_assign = copy.deepcopy(assign); best_ys = dict(ys); best_xof = dict(xof)
bestc = cost(assign, ys, xof)
print(f'[原板基线] 冲突={exact_conflict(_orig_ys, _orig_xof)}')
if exact_conflict(_orig_ys, _orig_xof): exact_conflict(_orig_ys, _orig_xof, debug=True)
print(f'初始 cost={bestc:.0f} 冲突={exact_conflict(ys, xof)} moves={moves}')
if exact_conflict(ys, xof): exact_conflict(ys, xof, debug=True)

# ---- 模拟退火 ----
random.seed(20260821)
ITERS = 50000
cur_assign = copy.deepcopy(assign); cur_ys = dict(ys); cur_xof = dict(xof); curc = bestc
T0, TE = 80000.0, 200.0
acc = 0
for it in range(ITERS):
    T = T0 * (TE/T0) ** (it/ITERS)
    new = copy.deepcopy(cur_assign)
    # 列分配固定, 仅搜索列内顺序(swap/循环移位)
    x = random.choice(COLS)
    if len(new[x]) >= 2:
        if random.random() < 0.75:
            a, b = random.sample(range(len(new[x])), 2)
            new[x][a], new[x][b] = new[x][b], new[x][a]
        else:
            new[x] = new[x][1:] + new[x][:1]
    nys, nxof, ok = build(new)
    if not ok: continue
    nc = cost(new, nys, nxof)
    if nc < curc or random.random() < math.exp((curc-nc)/T):
        cur_assign, cur_ys, cur_xof, curc = new, nys, nxof, nc; acc += 1
        if nc < bestc:
            bestc = nc; best_assign = copy.deepcopy(new); best_ys = dict(nys); best_xof = dict(nxof)

print(f'退火完成 best_cost={bestc:.0f} 接受={acc} 冲突={exact_conflict(best_ys, best_xof)}')
# 贪心精确修复残留冲突
best_assign, best_ys, best_xof = greedy_fix(best_assign, best_ys, best_xof)
print(f'修复后 冲突={exact_conflict(best_ys, best_xof)}')
if exact_conflict(best_ys, best_xof):
    exact_conflict(best_ys, best_xof, debug=True)

# 输出 layout.json（rot/layer 保持）
out = {}
for d in chips:
    out[d] = dict(x=best_xof[d], y=round(best_ys[d], 1), rot=info[d]['rot'], layer=info[d]['layer'])
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', OUT)

# 报告列分配与间隙
print('=== 最终列分配(上->下) + 间隙 ===')
for x in COLS:
    o = sorted(best_assign[x], key=lambda d:-best_ys[d])
    if not o:
        print(f'  x={x}: 空'); continue
    g = gap_for(sorted(o, key=lambda d:-info[d]['ideal']))
    seg = []
    for i in range(len(o)-1):
        a, b = o[i], o[i+1]
        gap = best_ys[a]-best_ys[b] - (info[a]['hy']+info[b]['hy'])
        seg.append(f'{a}/{b}={gap:.1f}')
    print(f'  x={x} gap={g:.1f}: '+' '.join(seg))
