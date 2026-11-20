import json, math, itertools, sys

# ---------- geometry ----------
# rot=90 pad layout per chip kind: pads at x=+-hx, y=center +- halfLen (step 100)
# pad shapes (unrotated list) -> at rot90 the local w/h swap; use stadium model
KIND = {
 'U7081':'p28','U7082':'p28','U7083':'p28','U7084':'p28',
 'U7065':'p20o','U7066':'p20o','U7071':'p20o','U7072':'p20o',
 'U7112':'p20c',
 'U7068':'p16a','U7069':'p16a','U7070':'p16a','U7073':'p16a','U7074':'p16a',
 'U7075':'p16a','U7076':'p16a','U7098':'p16a','U7099':'p16a',
 'U7089':'p16b','U7090':'p16b','U7093':'p16b','U7094':'p16b','U7103':'p16b','U7104':'p16b',
}
# hx, halfLen, core hx, core hy, radius
GEO = {
 'p28':  (307.1, 650, 0,    0,    35.45),   # 70.9 circle
 'p20o': (156.3, 450, 7.15, 0,    28.8),    # OVAL 57.6x71.9 -> rot90: 71.9 wide x 57.6 tall
 'p20c': (150.0, 450, 0,    0,    35.45),   # 70.9 circle
 'p16a': (144.9, 350, 0,    0,    31.5),    # 63 circle
 'p16b': (150.0, 350, 0,    0,    31.5),
}
NCHIP = {'p28':14,'p20o':10,'p20c':10,'p16a':8,'p16b':8}
RECTPIN = {'p28','p16a','p16b'}   # pin1 is RECT square (same size as circle diameter)

def pads(des, x, y):
    k = KIND[des]; hx, hl, chx, chy, r = GEO[k]
    n = NCHIP[k]//2
    out = []
    for i in range(n):
        yy = y - hl + i*100
        out.append((x-hx, yy, chx, chy, r, (k in RECTPIN and i==n-1)))
        out.append((x+hx, yy, chx, chy, r, False))
    if k in RECTPIN:
        # pin1 replaces the last right pad with a square of half-side r
        out[-1] = (x+hx, y+hl, r, r, 0, True)
        # pin numbering check: rot90 pin1 at (+hx, -hl) ; fix below
        out = [p for p in out]
    return out

def pads2(des, x, y):
    """exact: pin1 at (+hx,-halfLen) as square; pin N/2+1 at (+hx,+halfLen) circle"""
    k = KIND[des]; hx, hl, chx, chy, r = GEO[k]
    n = NCHIP[k]//2
    out = []
    for i in range(n):
        yy = y - hl + i*100
        left = (x-hx, yy, chx, chy, r)
        if i == 0:   # right column bottom = pin1 RECT for DIP
            right = (x+hx, yy, r, r, 0.0)
        else:
            right = (x+hx, yy, chx, chy, r)
        out.append(left); out.append(right)
    return out

def dist(a, b):
    dx = abs(a[0]-b[0]) - (a[2]+b[2])
    dy = abs(a[1]-b[1]) - (a[3]+b[3])
    dx = max(dx, 0.0); dy = max(dy, 0.0)
    return math.hypot(dx, dy) - a[4] - b[4]

BOARD = (0.0, 3937.0079, 0.0, -3228.3465)   # x0,x1,y_top,y_bottom
EDGE = 11.8
HDR = []
for i in range(32):
    yy = -70 - i*100
    for xx in (45,145):
        HDR.append((xx, yy, 31.5, 31.5, 0.0) if (i==31 and xx==145) else (xx, yy, 0,0,31.5))

def build(plan, gaps, offsets):
    """plan: list of columns, each list of (des, y). gaps: x gap between col i and i+1."""
    xs = []
    x = 225.0 + GEO[KIND[plan[0][0][0]]][0]
    xs.append(x)
    for i in range(1, len(plan)):
        hx_prev = GEO[KIND[plan[i-1][0][0]]][0]
        hx_cur  = GEO[KIND[plan[i][0][0]]][0]
        x = x + hx_prev + gaps[i-1] + hx_cur
        xs.append(x)
    allp = []
    for ci, col in enumerate(plan):
        for des, y in col:
            for p in pads2(des, xs[ci], y):
                allp.append((des, xs[ci], p))
    return xs, allp

def report(plan, gaps, offsets, verbose=True):
    xs, allp = build(plan, gaps, offsets)
    bycomp = {}
    for des, cx, p in allp: bycomp.setdefault(des, []).append(p)
    worst = []
    keys = list(bycomp)
    for i in range(len(keys)):
        for j in range(i+1, len(keys)):
            m = 1e9; wp = None
            for pa in bycomp[keys[i]]:
                for pb in bycomp[keys[j]]:
                    d = dist(pa, pb)
                    if d < m: m = d; wp = (pa, pb)
            worst.append((m, keys[i], keys[j], wp))
    worst.sort()
    # header
    hw = []
    for des in keys:
        m = 1e9
        for pa in bycomp[des]:
            for h in HDR:
                d = dist(pa, h)
                if d < m: m = d
        hw.append((m, des))
    hw.sort()
    # edges
    ew = []
    for des, cx, p in allp:
        left = p[0]-p[2]-p[4]
        right = BOARD[1]-(p[0]+p[2]+p[4])
        top = BOARD[2]-(p[1]+p[3]+p[4])   # y_top=0 ; pad top edge = y+hy+r
        bot = (p[1]-p[3]-p[4])-BOARD[3]
        ew.append((min(left,right,top,bot), des))
    ew.sort()
    if verbose:
        print('columns x:', [round(v,1) for v in xs])
        print('worst 12 chip-chip clearances:')
        for m,a,b,wp in worst[:12]:
            print('   %7.2f  %s-%s  %s %s' % (m,a,b,wp[0][:2],wp[1][:2]))
        print('worst chip-header: ', [(round(m,2),d) for m,d in hw[:3]])
        print('worst chip-board edge:', [(round(m,2),d) for m,d in ew[:3]])
        print('MIN chip-chip %.2f  (need >=6)'%worst[0][0])
    return worst[0][0], hw[0][0], ew[0][0], xs

if __name__ == '__main__':
    plan = [
      [('U7065',-60),('U7066',-1040),('U7112',-2020)],           # c1 20p
      [('U7081',-110),('U7082',-1490)],                          # c2 28p  (+50)
      [('U7071',-60),('U7072',-1040)],                           # c3 20p
      [('U7083',-110),('U7084',-1490)],                          # c4 28p  (+50)
      [('U7103',-60),('U7104',-840),('U7089',-1620),('U7090',-2400)],  # c5 16
      [('U7093',-110),('U7094',-890),('U7098',-1670),('U7099',-2450)], # c6 16 (+50)
      [('U7068',-60),('U7069',-840),('U7070',-1620),('U7073',-2400)],  # c7 16
      [('U7074',-110),('U7075',-890),('U7076',-1670)],           # c8 16 (+50)
    ]
    gaps = [60,60,60,60,60,60,60]
    offsets = [0,50,0,50,0,50,0,50]
    print(report(plan, gaps, offsets))
