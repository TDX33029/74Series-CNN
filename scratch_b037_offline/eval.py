#!/usr/bin/env python3
"""离线评估器：给定 layout({des:{x,y,rot,layer}})，计算 pin_deviation / wire_span /
严格约束(strict_check等价) / 每列相邻本体间隙。纯计算，不碰 EDA。"""
import json, math, re, collections

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\data\B03-7_MEMORY_board.json'
D = json.load(open(BOARD, encoding='utf-8'))
COMPS = {c['des']: c for c in D['comps']}
CHIPS = [c['des'] for c in D['comps'] if c['des'].startswith('U')]
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
def norm(n): return (n or '').upper()

# board bounds
poly = next(o['polygon'] for o in D['outline'] if o['polygon'] and o['polygon'][0]=='R')
X0, Y1, W, H = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
X1, Y0 = X0+W, Y1-H
EDGE = 11.8

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

BODY_L = {d: fpLW(COMPS[d]['fp'])[0] for d in CHIPS}
BODY_W = {d: fpLW(COMPS[d]['fp'])[1] for d in CHIPS}

def pad_r(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5

# relative pad centers per chip (rot stays 90)
REL = {d: [(p['x']-COMPS[d]['x'], p['y']-COMPS[d]['y'], pad_r(p)) for p in COMPS[d]['pins']] for d in CHIPS}

# pin_deviation ideal y & npin
J = next(c for c in D['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in J['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}
IDEAL = {}
NPIN = {}
for d in CHIPS:
    ns = set(p['net'] for p in COMPS[d]['pins'] if p['net'] in net_y)
    IDEAL[d] = sum(net_y[n] for n in ns)/len(ns) if ns else None
    NPIN[d] = len(ns)

# wire_span net structure: fixed points + U-chip relative points
net_pts = collections.defaultdict(list)
for c in D['comps']:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net_pts[p['net']].append((c['des'], p['x'], p['y']))
NETS = []
for n, pts in net_pts.items():
    fixed = [(x,y) for des,x,y in pts if des not in CHIPS]
    us = [(des, x-COMPS[des]['x'], y-COMPS[des]['y']) for des,x,y in pts if des in CHIPS]
    NETS.append((n, fixed, us))

def wire_span(layout):
    total = 0.0
    for n, fixed, us in NETS:
        xs = [p[0] for p in fixed]; ys = [p[1] for p in fixed]
        for des, rx, ry in us:
            xs.append(layout[des]['x']+rx); ys.append(layout[des]['y']+ry)
        if len(xs) < 2: continue
        total += (max(xs)-min(xs))+(max(ys)-min(ys))
    return total

def pin_dev(layout):
    rows=[]
    for d in CHIPS:
        rows.append((abs(layout[d]['y']-IDEAL[d]), d))
    return sum(r[0] for r in rows), rows

def same_layer_pad_clear(layout):
    """strict_check 等价: layer1 所有不同网络焊盘对 gap>=6；返回最小gap & 违规列表"""
    pads=[]
    for c in D['comps']:
        des=c['des']
        if des in layout:
            cx,cy = layout[des]['x'], layout[des]['y']
            for rx,ry,r in REL[des]:
                pads.append((cx+rx, cy+ry, r, p_net_get(des,rx,ry), des, c.get('layer')))
        else:
            for p in c['pins']:
                pads.append((p['x'],p['y'],pad_r(p),p.get('net'),des,c.get('layer')))
    viol=[]
    for i in range(len(pads)):
        x1,y1,r1,n1,d1,l1=pads[i]
        for j in range(i+1,len(pads)):
            x2,y2,r2,n2,d2,l2=pads[j]
            if d1==d2 or l1!=l2: continue
            if n1 and n2 and n1==n2: continue
            gap=math.hypot(x1-x2,y1-y2)-r1-r2
            if gap < 6.0: viol.append((gap,d1,d2))
    viol.sort()
    return viol

# map from (des, relx, rely) to net
def p_net_get(des, rx, ry):
    for p in COMPS[des]['pins']:
        if abs(p['x']-COMPS[des]['x']-rx)<0.01 and abs(p['y']-COMPS[des]['y']-ry)<0.01:
            return p.get('net')
    return None

def bounds_check(layout):
    ob=[]
    for d in CHIPS:
        x,y=layout[d]['x'],layout[d]['y']
        for rx,ry,r in REL[d]:
            px,py=x+rx,y+ry
            if px-r<X0+EDGE or px+r>X1-EDGE or py-r<Y0+EDGE or py+r>Y1-EDGE:
                ob.append((d,round(px),round(py)))
    return ob

def body_overlap(layout):
    ov=[]
    for i in range(len(CHIPS)):
        for j in range(i+1,len(CHIPS)):
            a,b=CHIPS[i],CHIPS[j]
            if COMPS[a]['layer']!=COMPS[b]['layer']: continue
            xa,ya=layout[a]['x'],layout[a]['y']; xb,yb=layout[b]['x'],layout[b]['y']
            ox=min(xa+BODY_W[a]/2,xb+BODY_W[b]/2)-max(xa-BODY_W[a]/2,xb-BODY_W[b]/2)
            oy=min(ya+BODY_L[a]/2,yb+BODY_L[b]/2)-max(ya-BODY_L[a]/2,yb-BODY_L[b]/2)
            if ox>0 and oy>0 and ox*oy>4: ov.append((a,b,round(ox*oy)))
    return ov

def col_gaps(layout, tol=1.0):
    """按 x 分列，返回每列(从上到下)相邻本体间隙列表"""
    cols=collections.defaultdict(list)
    for d in CHIPS:
        cols[round(layout[d]['x'])].append(d)
    out=[]
    for x in sorted(cols):
        cl=sorted(cols[x], key=lambda d:-layout[d]['y'])  # y 大(靠上/0)在前
        gaps=[]
        for a,b in zip(cl, cl[1:]):
            gap = abs(layout[a]['y']-layout[b]['y']) - (BODY_L[a]+BODY_L[b])/2
            gaps.append((a,b,round(gap,1)))
        out.append((x, cl, gaps))
    return out

def evaluate(layout, verbose=True):
    pd, rows = pin_dev(layout)
    ws = wire_span(layout)
    viol = same_layer_pad_clear(layout)
    ob = bounds_check(layout)
    bo = body_overlap(layout)
    cg = col_gaps(layout)
    if verbose:
        print(f'pin_dev={pd:.1f} (baseline 3443)   wire_span={ws:.0f} (baseline 181652)')
        print(f'  pad violations(<6): {len(viol)}  bound: {len(ob)}  body overlap: {len(bo)}')
        if viol: print('   worst pads:', viol[:5])
        if ob: print('   bound:', ob[:5])
        if bo: print('   body:', bo[:5])
        print('  每列相邻本体间隙:')
        for x, cl, gaps in cg:
            print(f'    x={x}: '+' '.join(f'{d}@{layout[d]["y"]:.1f}' for d in cl)+'  | gaps='+str(gaps))
        print('  各芯片偏差:')
        for dev,d,y,ideal,n in sorted([(abs(layout[d]['y']-IDEAL[d]),d,layout[d]['y'],IDEAL[d],NPIN[d]) for d in CHIPS], reverse=True):
            print(f'    {d} y={y:.1f} ideal={ideal:.1f} dev={dev:.1f} npin={n}')
    return dict(pd=pd, ws=ws, nviol=len(viol), nob=len(ob), nbo=len(bo), cg=cg, rows=rows)

if __name__=='__main__':
    base = {d:{'x':COMPS[d]['x'],'y':COMPS[d]['y'],'rot':COMPS[d]['rot'],'layer':COMPS[d]['layer']} for d in CHIPS}
    print('===== BASELINE (recompute) =====')
    evaluate(base)
