#!/usr/bin/env python3
"""B10-2_ARGMAX 完整阶段A+B 离线布局生成器 (纯离线, 不碰EDA)."""
import json, re, sys, math
from collections import defaultdict

BOARD = 'tools/B10_batch/data/B10-2_ARGMAX_board.json'
OUT   = 'tools/B10_batch/plans/B10-2_ARGMAX/layout.json'

# ---------- 参数 ----------
U_COLS = [400, 820, 1240, 1660, 2080, 2500, 2920]   # 7列, 列距420mil
U_GAP  = 10.0                                        # 同列本体间隙
U_TOP_FIRST = None                                   # 自动计算

LED_X   = 3845.5
LED_PITCH = 84.0
LED_CROSS = 155.0
LED_BOTTOM = -3165.0                                 # LEDP1 y (下移25mil: 顶部Q焊盘不越界)

Q_X_A, Q_X_B = 3430.0, 3535.0                        # Q 交错两列 (避让相邻Q焊盘)
R_X_SIG, R_X_VLED = 3355.0, 3615.0                   # 信号电阻 / +VLED电阻
RP_X = 3535.0

# LED 分组: 数据 -> 控制 -> 电源 (从上到下)
def natkey(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]

def led_groups(led_names):
    data, ctrl, pwr = [], [], []
    for n in led_names:
        if n.startswith('LEDP'):            pwr.append(n)
        elif re.search(r'SCORE_DATA|DATA\d|SCORE_ADDR|RESULT_IN', n): data.append(n)
        else:                                ctrl.append(n)
    return [sorted(data, key=natkey), sorted(ctrl, key=natkey), sorted(pwr, key=natkey)]

# U 列分配 (信号流: 计分锁存 -> 数据寄存 -> ARGMAX逻辑)
U_COLS_ASSIGN = [
    ['U13201','U13203','U13204'],                    # C1 PDIP-20
    ['U13205','U6004','U6006'],                      # C2
    ['U6007','U6008','U6010'],                       # C3 PDIP-20
    ['U6011','U6014','U6015'],                       # C4
    ['U6018','U6019','U6020'],                       # C5
    ['U6021','U6022','U6023'],                       # C6
    ['U6026','U6027','U6028','U6029'],               # C7 DIP-16 x4
]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4)

def center_y_range(h, padhalf):
    # y 向下为负; 板框 [-3228.35, 0], EDGE=11.8
    return (-3216.55 + padhalf, -11.8 - padhalf)

def main():
    d = json.load(open(BOARD, encoding='utf-8'))
    cm = {c['des']: c for c in d['comps']}
    layout = {}

    # ---------- 阶段A: U ----------
    col_report = []
    for ci, names in enumerate(U_COLS_ASSIGN):
        x = U_COLS[ci]
        units = []
        for n in names:
            L, W = fpLW(cm[n]['fp'])
            ph = max(p['y'] - cm[n]['y'] for p in cm[n]['pins'])  # 近似: 旋转后y半展=原x半展
            ph = max(abs(p['x'] - cm[n]['x']) for p in cm[n]['pins'])
            units.append((n, L, ph))
        # S_i = center_0 - center_i (自上而下堆叠的累计偏移)
        S = [0.0]
        for i in range(len(units)-1):
            S.append(S[-1] + units[i][1]/2 + units[i+1][1]/2 + U_GAP)
        lo = max(-3216.55 + S[i] + units[i][2] for i in range(len(units)))
        hi = min(-11.8   + S[i] - units[i][2] for i in range(len(units)))
        y_top = (lo+hi)/2
        cy = y_top
        for i,(n,L,ph) in enumerate(units):
            layout[n] = {'x': float(x), 'y': round(cy,2), 'rot': 90, 'layer': 1}
            if i < len(units)-1:
                cy -= (L/2 + units[i+1][1]/2 + U_GAP)
        col_report.append((ci+1,x,names,y_top,cy))

    # ---------- 网表配对 ----------
    leds = [c for c in d['comps'] if c['des'].startswith('LED')]
    qs   = [c for c in d['comps'] if c['des'].startswith('Q')]
    rs   = [c for c in d['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
    rps  = [c for c in d['comps'] if c['des'].startswith('RP')]
    def pm(c): return {p['n']: p['net'] for p in c['pins']}
    Lp = {c['des']: pm(c) for c in leds}
    Qp = {c['des']: pm(c) for c in qs}
    Rp = {c['des']: pm(c) for c in rs}
    qbyp3 = defaultdict(list); rbyp2 = defaultdict(list); rbyp1 = defaultdict(list)
    for q,m in Qp.items(): qbyp3[m.get('3')].append(q)
    for r,m in Rp.items():
        rbyp2[m.get('2')].append(r); rbyp1[m.get('1')].append(r)

    pair = {}   # led -> (q, r_sig, r_vled)
    for L,m in Lp.items():
        if L.startswith('LEDP'): continue
        q = qbyp3[m['1']][0]
        rv = rbyp2[m['2']][0]
        rsig = rbyp1[Qp[q]['1']][0]
        pair[L] = (q, rsig, rv)

    # ---------- 阶段B: LED ----------
    groups = led_groups([c['des'] for c in leds])
    ordered = groups[0] + groups[1] + groups[2]
    assert len(ordered) == 36 and set(ordered) == set(Lp)
    # 先从上往下排 y
    ys = []
    y = LED_BOTTOM + (len(groups[0])-1 + len(groups[1])-1)*LED_PITCH + 2*LED_CROSS
    seq = []
    for gi,g in enumerate(groups):
        for j,n in enumerate(g):
            seq.append((n, gi, y))
            y -= LED_PITCH
        if gi < len(groups)-1:
            y -= (LED_CROSS - LED_PITCH)  # 跨组距替代一个普通节距
    # 修正: 上面每次都减pitch, 跨组额外减(cross-pitch)
    assert abs(seq[-1][2] - LED_BOTTOM) < 0.5, (seq[-1][2], LED_BOTTOM)

    for idx,(n,gi,ly) in enumerate(seq):
        layout[n] = {'x': float(LED_X), 'y': round(ly,2), 'rot': 0, 'layer': 1}
        if n.startswith('LEDP'):
            layout['RP1'] = {'x': RP_X, 'y': round(ly,2), 'rot': 90, 'layer': 2}
        else:
            q, rsig, rv = pair[n]
            qx = Q_X_A if (idx % 2 == 0) else Q_X_B
            layout[q]    = {'x': qx,      'y': round(ly,2), 'rot': 90, 'layer': 2}
            layout[rsig] = {'x': R_X_SIG,  'y': round(ly,2), 'rot': 90, 'layer': 2}
            layout[rv]   = {'x': R_X_VLED, 'y': round(ly,2), 'rot': 90, 'layer': 2}

    # 完整性
    expect = set(c['des'] for c in d['comps'] if not c['des'].startswith('J'))
    missing = expect - set(layout)
    if missing: print('MISSING', sorted(missing)); sys.exit(2)
    extra = set(layout) - expect
    if extra: print('EXTRA', sorted(extra)); sys.exit(2)

    json.dump(layout, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', OUT, 'entries', len(layout))
    print('U columns:', [(c,x,len(ns)) for c,x,ns,_,_ in col_report])
    print('LED groups:', [len(g) for g in groups], 'y range', seq[0][2], seq[-1][2])
    print('Q x alternate A/B:', Q_X_A, Q_X_B, 'RP x', RP_X)
    # 明细表供报告使用
    for idx,(n,gi,ly) in enumerate(seq):
        if n.startswith('LEDP'):
            print(f'{idx+1:2d} {ly:8.1f} {n:20s} g{gi} RP1@{RP_X}')
        else:
            q,rsig,rv=pair[n]
            print(f'{idx+1:2d} {ly:8.1f} {n:20s} g{gi} {q:8s} {rsig:8s} {rv:8s}')

if __name__ == '__main__':
    main()
