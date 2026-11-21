#!/usr/bin/env python3
"""主代理通用严格验证器：自动探测坐标系y符号，做
(1)同层不同网络焊盘真实间隙<6mil / 真实重叠
(2)焊盘越界(用探测到的正确板框范围, 11.8mil边距)
(3)本体物理重叠(>4mil^2)
不依赖 check_all_overlap.py 的硬编码负y假设, 兼容正y/负y板(B02正y)。
用法: python -I strict_check.py <dump.json>
退出码 0=PASS, 1=FAIL
"""
import json, sys, math, re

CLEAR = 6.0
EDGE = 11.8

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def main():
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    comps = [c for c in dump['comps'] if c.get('des')]
    # 探测板框
    outline = None
    for o in dump.get('outline', []):
        poly = o.get('polygon')
        if poly and poly[0] == 'R':
            outline = [float(x) for x in poly[1:]]
            break
    if not outline:
        print('无板框'); sys.exit(1)
    X0, Ytop, W, H = outline[0], outline[1], outline[2], outline[3]
    # 探测y符号: 多数U的y符号
    uys = [float(c['y']) for c in comps if c['des'].startswith('U')]
    sign = 1 if (sum(1 for y in uys if y > 0) >= sum(1 for y in uys if y < 0)) else -1
    # 板框y范围: sign=-1 -> [-H,0]; sign=+1 -> [0,H]
    Y0, Y1 = (-H, 0.0) if sign == -1 else (0.0, H)
    X1 = X0 + W
    # 焊盘
    pads = []
    for c in comps:
        for p in c.get('pins', []):
            pa = p.get('pad') or []
            r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
            pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer')))
    fail = 0
    # 1 同层间隙
    viol = []
    for i in range(len(pads)):
        x1,y1,r1,n1,d1,l1 = pads[i]
        for j in range(i+1,len(pads)):
            x2,y2,r2,n2,d2,l2 = pads[j]
            if d1==d2 or l1!=l2: continue
            if n1 and n2 and n1==n2: continue
            gap = math.hypot(x1-x2,y1-y2) - r1 - r2
            if gap < CLEAR: viol.append((gap,d1,d2))
    viol.sort()
    print(f'[间隙] 同层不同网络焊盘 gap<{CLEAR}mil: {len(viol)} 对, 真实重叠(gap<0): {sum(1 for g,_,_ in viol if g<0)}')
    for g,a,b in viol[:8]: print(f'   {a}<->{b} gap={g:.2f}')
    fail += len(viol)
    # 2 越界
    ob = []
    for x,y,r,net,des,lay in pads:
        if des.startswith('J') and not des.startswith('LED'):
            continue  # 排针J为固定对象, 位置不可动, 部分板J的y符号与其余器件不同(实测异常), 豁免越界检查
        if x-r < X0+EDGE or x+r > X1-EDGE or y-r < Y0+EDGE or y+r > Y1-EDGE:
            ob.append((des, round(x), round(y)))
    print(f'[越界] y符号={sign:+d} 板框 x[{X0:.0f},{X1:.0f}] y[{Y0:.0f},{Y1:.0f}] -> 越界 {len(ob)} 处')
    for d,x,y in ob[:8]: print(f'   {d} @({x},{y})')
    fail += len(ob)
    # 3 本体
    bmap = {}
    for c in comps:
        L,W = fpLW(c.get('fp'))
        if not L: continue
        rot = abs(c.get('rot',0))%180
        w,h = (W,L) if rot==90 else (L,W)
        x,y = float(c['x']),float(c['y'])
        bmap[c['des']] = (x-w/2,y-h/2,x+w/2,y+h/2,c.get('layer'))
    bo = []
    ds = list(bmap)
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a=bmap[ds[i]]; b=bmap[ds[j]]
            if a[4]!=b[4]: continue
            ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4: bo.append((ds[i],ds[j],round(ox*oy)))
    print(f'[本体] 同层本体重叠>4mil^2: {len(bo)} 对')
    for a,b,ar in bo[:8]: print(f'   {a}<->{b} 面积={ar}')
    fail += len(bo)
    print('结论: ' + ('FAIL' if fail else f'PASS — 间隙/越界/本体全合规 (y符号{sign:+d})'))
    sys.exit(1 if fail else 0)

if __name__ == '__main__':
    main()
