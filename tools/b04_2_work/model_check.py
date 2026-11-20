import json, math

# chip geometry model: designator -> (kind, x, y)
# kinds: 20p (hx=156.3, halfLen=450, rx=35.95, ry=28.8)
#        16p (hx=144.9, halfLen=350, rx=31.5, ry=31.5)
#        16p2 (U7085 hx=150, halfLen=350, rx=31.5)
#        28p (hx=307.1, halfLen=650, rx=35.45, ry=35.45)
#        14p (hx=150, halfLen=300, rx=31.5)
KIND = {
 'U7049':'20p','U7052':'20p','U7053':'20p','U7054':'20p','U7059':'20p','U7060':'20p',
 'U7051':'16p','U7055':'16p','U7056':'16p','U7057':'16p','U7058':'16p','U7061':'16p',
 'U7062':'16p','U7063':'16p','U7064':'16p','U7067':'16p','U7085':'16p2','U7086':'16p',
 'U7087':'16p','U7088':'16p',
 'U7077':'28p','U7078':'28p','U7079':'28p','U7080':'28p',
 'U7186':'14p',
}
GEO = {'20p':(156.3,450,35.95,28.8),'16p':(144.9,350,31.5,31.5),'16p2':(150,350,31.5,31.5),
       '28p':(307.1,650,35.45,35.45),'14p':(150,300,31.5,31.5)}

X = {'c1':381.3,'c2':763.9,'c3':1128.1,'c4':1496.9,'c5':2011.9,'c6':2694.1,'c7':3214.2,'c8':3565.1}
COLS = {
 'c1':[('U7049',-500),('U7052',-1500),('U7053',-2500)],
 'c2':[('U7054',-550),('U7059',-1550),('U7060',-2550)],
 'c3':[('U7051',-400),('U7055',-1200),('U7056',-2000),('U7057',-2800)],
 'c4':[('U7058',-400),('U7061',-1200),('U7062',-2000),('U7063',-2800)],
 'c5':[('U7077',-750),('U7078',-2150)],
 'c6':[('U7079',-800),('U7080',-2200)],
 'c7':[('U7064',-450),('U7067',-1250),('U7085',-2050),('U7186',-2800)],
 'c8':[('U7086',-500),('U7087',-1300),('U7088',-2100)],
}
BOARD = (0,3937.0079,-3228.3465,0)
LED_X = 3832.0

def pads_of(des, x, y):
    kind = KIND[des]; hx,hl,rx,ry = GEO[kind]
    ps=[]
    for side in (-1,1):
        for k in range(0 if kind!='14p' else 0, 7 if kind=='14p' else (10 if kind=='20p' else (14 if kind=='28p' else 8))):
            pass
    n = {'20p':10,'16p':8,'16p2':8,'28p':14,'14p':7}[kind]
    lo = -hl
    for side in (-1,1):
        for i in range(n):
            ps.append((x+side*hx, y+lo+i*100, rx, ry))
    return ps

def rect_dist(a,b):
    # conservative circle distance: center distance minus sum of max radii
    return math.hypot(a[0]-b[0], a[1]-b[1]) - (max(a[2],a[3])+max(b[2],b[3]))

# 1) all chip pads
allpads=[]
for col,chips in COLS.items():
    x = X[col]
    for des,y in chips:
        for p in pads_of(des,x,y):
            allpads.append((des,p))
# 2) board edge check
for des,p in allpads:
    d = [p[0]-p[2], 3937.0079-(p[0]+p[2]), (p[1]-p[3])+3228.3465, -(p[1]+p[3])]
    m=min(d)
    if m<11.8:
        print('EDGE VIOLATION',des,p,round(m,2))
print('chip pads',len(allpads))

# 3) pairwise min clearance between different components
def comp_groups():
    d={}
    for des,p in allpads: d.setdefault(des,[]).append(p)
    return d
cg=comp_groups()
worst=[]
for a in cg:
    for b in cg:
        if a>=b: continue
        m=1e9; pair=None
        for pa in cg[a]:
            for pb in cg[b]:
                dd=rect_dist(pa,pb)
                if dd<m: m=dd; pair=(pa,pb)
        worst.append((m,a,b,pair))
worst.sort()
print('\nWorst chip-chip clearances (edge gap):')
for m,a,b,pair in worst[:12]:
    print(f'  {m:7.2f}  {a}-{b}  {pair[0][:2]} vs {pair[1][:2]}')
print('min clearance', round(worst[0][0],2))

# 4) header clearance
hdr=[]
for yy in range(-3170,-69,100):
    for xx in (45,145):
        hdr.append((xx,yy,31.5,31.5))
hm=1e9
for des,p in allpads:
    for h in hdr:
        hm=min(hm,rect_dist(p,h))
print('header min gap', round(hm,2))

# 5) LED/module model
# LED pads: 100 span, radius 27.55, at x±50, y
def led_pads(x,y): return [(x-50,y,27.55,27.55),(x+50,y,27.55,27.55)]
# module: R10k x=3524, R1k x=3586, Q rot90 x alternates 3555/3575
def r_pads(x,y,r=0):
    if r==0: return [(x-17,y,11.15,10.65),(x+17,y,11.15,10.65)]
def q_pads(x,y,rot=90):
    if rot==90:
        return [(x+37.4,y+39.3,12.8,19.7),(x-37.4,y+39.3,12.8,19.7),(x,y-39.4,12.8,19.7)]
    return [(x+39.3,y-37.4,19.7,12.8),(x+39.3,y+37.4,19.7,12.8),(x-39.4,y,19.7,12.8)]
lp=led_pads(LED_X,-810)
print('LED right edge', LED_X+50+27.55, 'top edge', -810+27.55)

# module strip vs chips check
modpads=[]
for i,y in enumerate([-1000,-1500,-2000,-2500,-3000]):
    modpads += [('R10k',p) for p in r_pads(3526,y)]
    modpads += [('R1k',p) for p in r_pads(3590,y)]
    modpads += [('Q',p) for p in q_pads(3555 if i%2==0 else 3575,y)]
mm=1e9; mp=None
for name,p in modpads:
    for des,cp in allpads:
        dd=rect_dist(p,cp)
        if dd<mm: mm=dd; mp=(name,p,des,cp)
print('module vs chip pad min gap', round(mm,2), mp)
# module vs header / LED
for nm,x,y in [('R10k',3526,-2000),('R1k',3590,-2000),('Q',3555,-2000),('Q',3575,-2000)]:
    if nm=='Q': ps=q_pads(x,y)
    else: ps=r_pads(x,y)
    for p in ps:
        for q in led_pads(LED_X,y):
            dd=rect_dist(p,q)
            if dd<88: print('88 violation vs LED', nm, round(dd,1))
