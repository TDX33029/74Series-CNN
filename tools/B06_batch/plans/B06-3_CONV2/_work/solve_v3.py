#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 第三次布局求解器（纯离线）。
用 numpy 向量化实现与 strict_check_all.py 完全一致的几何判据，做退火搜索。
输出候选 layout.json 到指定路径。
"""
import json, math, re, sys, time, os
import numpy as np

BOARD = 'tools/B06_batch/data/B06-3_CONV2_board.json'
XMAX_U = 3320.0          # 用户放宽后的硬上限
CLEAR = 6.0              # checker 同层焊盘间隙阈值
EDGE = 11.8
THSMD_MIN = 25.0         # checker 参考线（真实重叠 gap<0 才判 FAIL）
TARGET_PAD = 8.0         # 我们追求的安全余量
TARGET_THSMD = 8.0
TARGET_BGAP = 8.0
W_OV = float(os.environ.get('W_OV', '0.003'))

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def load():
    b = json.load(open(BOARD, encoding='utf-8'))
    comps = b['comps']
    U = [c for c in comps if c['des'].startswith('U')]
    # 板框
    outline = None
    for o in b.get('outline', []):
        poly = o.get('polygon')
        if poly and poly[0] == 'R':
            outline = [float(x) for x in poly[1:]]
            break
    X0, Ytop, W, H = outline[0], outline[1], outline[2], outline[3]
    Y0 = -H
    # 固定层1器件（J + LED + 其它 layer1 非U）
    fixed1 = [c for c in comps if c.get('layer') == 1 and not c['des'].startswith('U')]
    # 背面 SMD 焊盘 (layer2, Q/R/RP)
    smd = []
    for c in comps:
        if c.get('layer') == 2 and c['des'].startswith(('Q', 'R')):
            for p in c.get('pins', []):
                pa = p.get('pad') or []
                r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
                smd.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des']))
    return b, comps, U, fixed1, smd, (X0, Y0, X0+W, Y0+H)

b, comps, U, fixed1, smd, boardbox = load()
N = len(U)
X0, Y0B, X1, Y1B = boardbox

# ---- 预计算每个 U 的本地焊盘（原 rot=90 参考帧）----
MAXP = 20
upad = np.zeros((N, MAXP), dtype=np.float64)   # local px
upady = np.zeros((N, MAXP), dtype=np.float64)
upadr = np.zeros((N, MAXP), dtype=np.float64)
upadn = np.zeros((N, MAXP), dtype=np.int32)     # net id
upadm = np.zeros((N, MAXP), dtype=bool)
netmap = {}
nid = 1
def netid(s):
    global nid
    if not s: return 0
    if s not in netmap:
        netmap[s] = nid; nid += 1
    return netmap[s]

UL, UW = [], []
for i, c in enumerate(U):
    L, Wd = fpLW(c['fp'])
    UL.append(L); UW.append(Wd)
    for k, p in enumerate(c['pins']):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        upad[i, k] = p['x'] - c['x']
        upady[i, k] = p['y'] - c['y']
        upadr[i, k] = r
        upadn[i, k] = netid(p.get('net') or '')
        upadm[i, k] = True
UL = np.array(UL); UW = np.array(UW)

# 固定层1焊盘（绝对坐标）
fpx = []; fpy = []; fpr = []; fpn = []; fcid = []
cid = 0
for c in fixed1:
    cid += 1
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        fpx.append(p['x']); fpy.append(p['y']); fpr.append(r)
        fpn.append(netid(p.get('net') or '')); fcid.append(cid)
fpx = np.array(fpx); fpy = np.array(fpy); fpr = np.array(fpr)
fpn = np.array(fpn); fcid = np.array(fcid)

# 固定层1本体矩形（有 fp 且能解析 L-W 的）
fbody = []
for c in fixed1:
    L, Wd = fpLW(c.get('fp'))
    if not L: continue
    rot = abs(c.get('rot', 0)) % 180
    w, h = (Wd, L) if rot == 90 else (L, Wd)
    x, y = c['x'], c['y']
    fbody.append((x-w/2, y-h/2, x+w/2, y+h/2, c['des']))

# SMD 焊盘数组
spx = np.array([p[0] for p in smd]); spy = np.array([p[1] for p in smd])
spr = np.array([p[2] for p in smd]); spn = np.array([netid(p[3]) for p in smd])

# J 排针网表理想 y（软指标用）：每个网络在 J 上的 pin y 列表
jnets = {}
for c in comps:
    if c['des'].startswith('J'):
        for p in c['pins']:
            nt = p.get('net') or ''
            if nt: jnets.setdefault(nt, []).append(p['y'])

def pad_positions(x, y, rot):
    """返回 (N,MAXP,2) 绝对焊盘坐标 + radius + net + mask。
    rot: 0 或 90；delta = rot-90。用与 make_layout_dump.rotate 相同的 y向下旋转矩阵。"""
    delta = np.deg2rad(rot - 90.0)
    cs = np.cos(delta)[:, None]; sn = np.sin(delta)[:, None]
    # rotate(px,py) -> (px*cs+py*sn, -px*sn+py*cs)
    ox = upad*cs + upady*sn
    oy = -upad*sn + upady*cs
    ax = x[:, None] + ox
    ay = y[:, None] + oy
    return ax, ay

def body_rects(x, y, rot):
    r90 = (rot == 90)
    w = np.where(r90, UW, UL)
    h = np.where(r90, UL, UW)
    return np.stack([x-w/2, y-h/2, x+w/2, y+h/2], axis=1)  # (N,4)

# ---- 预计算常量（不随坐标变化）----
NCONST = N
_UCID = np.repeat(np.arange(N)[:, None], MAXP, axis=1)[upadm]
PX_FIX = fpx; PY_FIX = fpy
PR_ALL = np.concatenate([np.broadcast_to(upadr, (N,MAXP))[upadm], fpr])
PN_ALL = np.concatenate([np.broadcast_to(upadn, (N,MAXP))[upadm], fpn])
PC_ALL = np.concatenate([_UCID, fcid + N])
M = len(PR_ALL)
_IU1, _IU2 = np.triu_indices(M, 1)
_SUMR = (PR_ALL[:, None] + PR_ALL[None, :])[_IU1, _IU2]
_MASK_PAIR = ~((PC_ALL[_IU1] == PC_ALL[_IU2]) |
               ((PN_ALL[_IU1] > 0) & (PN_ALL[_IU2] > 0) & (PN_ALL[_IU1] == PN_ALL[_IU2])))
# TH-SMD 常量
_UR = np.broadcast_to(upadr, (N,MAXP))[upadm]
_UN = np.broadcast_to(upadn, (N,MAXP))[upadm]
_SUMR_T = _UR[:, None] + spr[None, :]
_MASK_T = ~((_UN[:, None] > 0) & (spn[None, :] > 0) & (_UN[:, None] == spn[None, :]))
# 固定层1 body 数组
if fbody:
    _FB = np.array([[a,b,c2,d] for (a,b,c2,d,_) in fbody])
else:
    _FB = np.empty((0,4))

def evaluate(x, y, rot, soft_weight=1.0):
    """返回 (energy, hardenergy, detail dict)。energy 越小越好，0=完全合规。"""
    N = len(x)
    ax, ay = pad_positions(x, y, rot)
    # ---------- 1. 同层焊盘 (U pads + 固定层1 pads) ----------
    ux = ax[upadm]; uy = ay[upadm]
    PX = np.concatenate([ux, PX_FIX]); PY = np.concatenate([uy, PY_FIX])
    dx = PX[_IU1] - PX[_IU2]
    dy = PY[_IU1] - PY[_IU2]
    g = np.sqrt(dx*dx + dy*dy) - _SUMR
    viol = g[_MASK_PAIR]             # 需要 >= TARGET_PAD
    pad_def = np.sum(np.maximum(0.0, TARGET_PAD - viol))
    pad_hard = np.sum(np.maximum(0.0, CLEAR - viol))
    # ---------- 2. 越界 (仅U pads) ----------
    edge_def = 0.0
    edge_hard = 0.0
    ur = np.broadcast_to(upadr, (N, MAXP))[upadm]   # 逐焊盘半径
    lo_x = X0 + EDGE; hi_x = X1 - EDGE; lo_y = Y0B + EDGE; hi_y = Y1B - EDGE
    ex = np.maximum(0.0, lo_x - (ux - ur)) + np.maximum(0.0, (ux + ur) - hi_x)
    ey = np.maximum(0.0, lo_y - (uy - ur)) + np.maximum(0.0, (uy + ur) - hi_y)
    edge_def = np.sum(ex + ey)
    # ---------- 3. 本体 (U + 固定层1) ----------
    br = body_rects(x, y, rot)                      # (N,4)
    rects = np.concatenate([br, _FB], axis=0) if len(_FB) else br
    K = len(rects)
    _ri, _rj = np.triu_indices(K, 1)
    A = rects[_ri]; B = rects[_rj]
    # 只看至少一片是 U 的配对（固定-固定在基线已通过）
    any_u = (_ri < N) | (_rj < N)
    ox = np.minimum(A[:,2], B[:,2]) - np.maximum(A[:,0], B[:,0])
    oy = np.minimum(A[:,3], B[:,3]) - np.maximum(A[:,1], B[:,1])
    ov = np.where((ox > 0) & (oy > 0) & any_u, ox*oy, 0.0)
    ov_area = float(ov.sum())
    # 本体间隙：x 投影接近 (ox>-40) 且未重叠时，中心距-半长和 < TARGET_BGAP
    cy1 = (A[:,1]+A[:,3])/2; cy2 = (B[:,1]+B[:,3])/2
    hl1 = (A[:,3]-A[:,1])/2; hl2 = (B[:,3]-B[:,1])/2
    gc = np.abs(cy1-cy2) - (hl1+hl2)
    near = any_u & (ox > -40.0) & ~((ox > 0) & (oy > 0))
    body_gap_def = float(np.sum(np.where(near & (gc < TARGET_BGAP), TARGET_BGAP - gc, 0.0)))
    # ---------- 4. 异层 TH-SMD ----------
    tdx = ux[:, None] - spx[None, :]
    tdy = uy[:, None] - spy[None, :]
    tgap = np.sqrt(tdx*tdx + tdy*tdy) - _SUMR_T
    tg = tgap[_MASK_T]
    th_real = np.sum(np.maximum(0.0, -tg))     # 真实重叠深度
    th_close = np.sum(np.maximum(0.0, TARGET_THSMD - tg))
    # ---------- 5. 软指标：排针理想 y 偏差 ----------
    soft = 0.0
    for i, c in enumerate(U):
        ideal = []
        for p in c['pins']:
            nt = p.get('net') or ''
            if nt in jnets:
                ideal.extend(jnets[nt])
        if ideal:
            soft += abs(float(y[i]) - float(np.mean(ideal)))
    hard = pad_hard*0.8 + edge_def*0.8 + ov_area*W_OV + th_real*1.5
    E = (pad_def*0.8 + edge_def*0.8 + ov_area*W_OV + body_gap_def*0.025
         + th_real*1.5 + th_close*0.03 + soft*soft_weight*0.00002)
    detail = dict(pad_def=pad_def, pad_hard=pad_hard, edge_def=edge_def,
                  ov_area=ov_area, body_gap_def=body_gap_def,
                  th_real=th_real, th_close=th_close, soft=soft, hard=hard)
    return E, hard, detail

def feasible(x, y, rot):
    """严格按 checker 判据，返回是否全部硬约束满足。"""
    E, hard, d = evaluate(x, y, rot)
    return (d['pad_hard'] < 1e-9 and d['edge_def'] < 1e-9
            and d['ov_area'] < 1e-9 and d['th_real'] < 1e-9)

def print_state(tag, x, y, rot):
    E, hard, d = evaluate(x, y, rot)
    print(f'{tag}: E={E:.1f} hard={hard:.1f} pad_def={d["pad_def"]:.1f} '
          f'edge={d["edge_def"]:.1f} ov={d["ov_area"]:.1f} bgap={d["body_gap_def"]:.1f} '
          f'threal={d["th_real"]:.1f} thclose={d["th_close"]:.1f} soft={d["soft"]:.0f} '
          f'feasible={feasible(x,y,rot)}')
    return E, hard, d

# ---------- 初始解 ----------
def seed_from(path):
    d = json.load(open(path, encoding='utf-8'))
    x = np.array([d[c['des']]['x'] for c in U])
    y = np.array([d[c['des']]['y'] for c in U])
    rot = np.array([d[c['des']]['rot'] for c in U])
    return x, y, rot

def seed_grid(ncol=9):
    xs = np.linspace(210, 3210, ncol)
    order = sorted(range(N), key=lambda i: -UL[i])
    x = np.zeros(N); y = np.zeros(N); rot = np.full(N, 90.0)
    colcnt = np.zeros(ncol, dtype=int)
    for i in order:
        c = int(np.argmin(colcnt))
        colcnt[c] += 1
        x[i] = xs[c]
        # 在该列内堆叠
        y[i] = -80 - colcnt[c]*(UL[i]+12)
    return x, y, rot

def seed_v2_rot():
    x, y, rot = seed_from('tools/B06_batch/plans/B06-3_CONV2/layout_v2_failed.json')
    # 把两对重叠芯片横置以试探
    for des in ['U8122', 'U8123', 'U8100', 'U8113']:
        idx = [i for i,c in enumerate(U) if c['des']==des][0]
        rot[idx] = 0
    return x, y, rot

def anneal(x, y, rot, iters=60000, T0=8.0, T1=0.02, soft_w=0.5, seed=0, check_period=2000,
           movable=None, sig0=180.0, sig1=3.0, forbid_overlap=False):
    rng = np.random.default_rng(seed)
    x = x.copy(); y = y.copy(); rot = rot.copy()
    pool = np.array(movable, dtype=int) if movable is not None else np.arange(N)
    E, hard, d = evaluate(x, y, rot, soft_w)
    best = (E, x.copy(), y.copy(), rot.copy(), hard, d)
    t0 = time.time()
    for it in range(iters):
        T = T0 * (T1/T0)**(it/iters)
        sig = sig0 * (sig1/sig0)**(it/iters)
        mtype = rng.integers(0, 10)
        i = int(pool[rng.integers(0, len(pool))])
        ox, oy, orot = x[i], y[i], rot[i]
        xbak, ybak, rbak = x.copy(), y.copy(), rot.copy()
        if mtype < 5:
            x[i] += rng.normal(0, sig); y[i] += rng.normal(0, sig)
        elif mtype == 5:
            rot[i] = 0.0 if rot[i] == 90.0 else 90.0
        elif mtype in (6, 7):
            j = int(pool[rng.integers(0, len(pool))])
            x[i], x[j] = x[j], x[i]
            y[i], y[j] = y[j], y[i]
            rot[i], rot[j] = rot[j], rot[i]
        elif mtype == 8:
            # 传送到随机合法区域
            x[i] = rng.uniform(200, XMAX_U)
            y[i] = rng.uniform(-3050, -150)
        else:
            # 微调整列（附近x的芯片一起动）
            grp = np.where((np.abs(x - x[i]) < 130))[0]
            grp = np.array([g for g in grp if g in set(pool.tolist())], dtype=int)
            if len(grp) == 0: grp = np.array([i])
            dy = rng.normal(0, sig)
            y[grp] += dy
        # 硬上限约束（软惩罚已含在E内；这里直接夹紧加速收敛）
        x[i] = min(max(x[i], 180.0), XMAX_U)
        y[i] = min(max(y[i], -3070.0), -90.0)
        E2, hard2, d2 = evaluate(x, y, rot, soft_w)
        if forbid_overlap and d2['ov_area'] > 1e-9 and d['ov_area'] < 1e-9:
            x[:], y[:], rot[:] = xbak, ybak, rbak
            continue
        if E2 <= E or rng.random() < math.exp(-min(50.0, (E2-E)/max(T,1e-6))):
            E, hard, d = E2, hard2, d2
            # 以"硬违规量(严格判据)"为主键选最优，能量作次级键
            if hard2 < best[4] - 1e-12 or (abs(hard2-best[4]) <= 1e-12 and E2 < best[0]):
                best = (E2, x.copy(), y.copy(), rot.copy(), hard2, d2)
        else:
            x[:], y[:], rot[:] = xbak, ybak, rbak
        if check_period and (it+1) % check_period == 0:
            print(f'  it={it+1:5d} T={T:.3f} bestE={best[0]:.1f} besthard={best[4]:.1f} '
                  f't={time.time()-t0:.0f}s', flush=True)
            if best[4] < 1e-9:
                print('  >>> 找到硬约束全0解，提前停止', flush=True)
                break
    return best

def save_layout(x, y, rot, path):
    d = {}
    for i, c in enumerate(U):
        d[c['des']] = dict(x=round(float(x[i]),1), y=round(float(y[i]),1),
                           rot=int(round(float(rot[i]))), layer=1)
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'test'
    if mode == 'test':
        for nm, fn in [('v2', lambda: seed_from('tools/B06_batch/plans/B06-3_CONV2/layout_v2_failed.json')),
                       ('grid9', lambda: seed_grid(9)),
                       ('v2rot', seed_v2_rot)]:
            x,y,rot = fn(); print_state(nm, x, y, rot)
    elif mode == 'patch':
        iters = int(sys.argv[2]) if len(sys.argv) > 2 else 15000
        seedname = sys.argv[3] if len(sys.argv) > 3 else 'v2'
        x0,y0,r0 = seed_from('tools/B06_batch/plans/B06-3_CONV2/layout_v2_failed.json')
        # 右区拥挤芯片（含两对重叠者）+ 其近邻
        movenames = ['U15006','U8100','U8104','U8105','U8113','U8122','U8123','U8115','U8102','U15010']
        movable = [i for i,c in enumerate(U) if c['des'] in movenames]
        print('movable', [U[i]['des'] for i in movable], flush=True)
        print_state('start', x0,y0,r0)
        best = anneal(x0,y0,r0, iters=iters, seed=7, movable=movable,
                      T0=60.0, T1=0.05, check_period=1000)
        print_state('best', best[1],best[2],best[3])
        save_layout(best[1],best[2],best[3],
                    'tools/B06_batch/plans/B06-3_CONV2/_work/patch_candidate.json')
    elif mode == 'refine':
        iters = int(sys.argv[2]) if len(sys.argv) > 2 else 30000
        src = sys.argv[3] if len(sys.argv) > 3 else 'construct_candidate.json'
        T0 = float(sys.argv[4]) if len(sys.argv) > 4 else 40.0
        T1 = float(sys.argv[5]) if len(sys.argv) > 5 else 0.05
        sig0 = float(sys.argv[6]) if len(sys.argv) > 6 else 35.0
        sig1 = float(sys.argv[7]) if len(sys.argv) > 7 else 2.0
        seedn = int(sys.argv[8]) if len(sys.argv) > 8 else 3
        out = sys.argv[9] if len(sys.argv) > 9 else 'refine_candidate.json'
        x0,y0,r0 = seed_from('tools/B06_batch/plans/B06-3_CONV2/_work/'+src)
        print_state('start', x0,y0,r0)
        forbid = (os.environ.get('FORBID_OV','0')=='1')
        best = anneal(x0,y0,r0, iters=iters, seed=seedn, soft_w=0.0,
                      T0=T0, T1=T1, sig0=sig0, sig1=sig1, check_period=2000,
                      forbid_overlap=forbid)
        print_state('best', best[1],best[2],best[3])
        save_layout(best[1],best[2],best[3],
                    'tools/B06_batch/plans/B06-3_CONV2/_work/'+out)
    elif mode == 'run':
        iters = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
        seeds = [
            ('v2', lambda: seed_from('tools/B06_batch/plans/B06-3_CONV2/layout_v2_failed.json')),
            ('v2rot', seed_v2_rot),
            ('grid9', lambda: seed_grid(9)),
            ('grid8', lambda: seed_grid(8)),
        ]
        overall = None
        for si,(nm,fn) in enumerate(seeds):
            print(f'===== seed {nm} =====', flush=True)
            x0,y0,r0 = fn(); print_state('start', x0,y0,r0)
            best = anneal(x0,y0,r0, iters=iters, seed=100+si)
            print_state(f'best[{nm}]', best[1],best[2],best[3])
            if overall is None or best[0] < overall[0]:
                overall = best
        print('===== OVERALL BEST =====')
        print_state('overall', overall[1],overall[2],overall[3])
        save_layout(overall[1],overall[2],overall[3],
                    'tools/B06_batch/plans/B06-3_CONV2/_work/candidate.json')
