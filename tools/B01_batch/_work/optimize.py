#!/usr/bin/env python3
"""B01_SUPERVISOR 离线布局优化（纯离线，不碰EDA）。
- 列分配保持不变；FREE 列内做顺序+y优化，LOCK 列保持原y(仅U1024下移4mil修越界)。
- 硬约束：同层不同网络焊盘间隙>=6.5mil(余量)、列内本体间隙>=10mil、板框边距>=11.8。
- 目标：排针y偏差(主) + 走线跨度(次) + 连接多的靠左 + 本体间隙奖励。
- 用 numpy 精确计算焊盘间距（逐焊盘，非bbox）。
输出 layout.json。
"""
import json, re, collections, math, random, copy, sys
import numpy as np

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\data\B01_SUPERVISOR_board.json'
OUT   = r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\plans\B01_SUPERVISOR\layout.json'
d = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']:c for c in d['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

# board
poly = next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
BX0=float(poly[1]); BY1=float(poly[2]); BX1=BX0+float(poly[3]); BY0=BY1-float(poly[4])
TOP_LIM = -15.0; BOT_LIM = BY0+15.0   # 3.2mil margin beyond 11.8 rule

def fp_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800.0
def rpad(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

Us=[c for c in d['comps'] if c['des'].startswith('U')]
chips=[c['des'] for c in Us]
COLS=sorted(set(round(c['x']) for c in Us))
COLX={}
for c in Us: COLX[c['des']]=c['x']

L={c['des']:fp_L(c['fp']) for c in Us}
# pad relative arrays (dx,dy,r) + net list, absolute later
PADS={}
for c in Us:
    cx,cy=c['x'],c['y']
    arr=[];nets=[]
    for p in c['pins']:
        arr.append((p['x']-cx,p['y']-cy,rpad(p))); nets.append(p.get('net') or '')
    PADS[c['des']]=(np.array(arr,dtype=float),nets)

def vh_of(des):
    a,n=PADS[des]; return float(np.max(np.abs(a[:,1])+a[:,2]))

# J nets ideal y
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};nJ={}
for c in Us:
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    nJ[c['des']]=len(ns)
    ideal[c['des']]=sum(net_y[n] for n in ns)/len(ns) if ns else None

# net -> list of (des, dx,dy,r) for U pins; fixed nets pad coords static
net_u=collections.defaultdict(list)
for des,(a,nets) in PADS.items():
    for k,(dx,dy,r) in enumerate(a):
        nn=nets[k]
        if nn and norm(nn) not in SKIP: net_u[nn].append((des,dx,dy,r))
fixed_net_pts=collections.defaultdict(list)
for c in d['comps']:
    if c['des'].startswith('U'):continue
    for p in c['pins']:
        nn=p.get('net') or ''
        if nn and norm(nn) not in SKIP: fixed_net_pts[nn].append((p['x'],p['y']))

# original centers
OY={c['des']:c['y'] for c in Us}
# columns membership (fixed)
COLCH={x:[c['des'] for c in Us if round(COLX[c['des']])==x] for x in COLS}
LOCK={x for x in COLS if x>=3100}   # x=3118,3515 conservatively locked

def pair_gap(a,b):
    """min body gap so that pad gap>=8 with margin; e = pad overhang beyond body end."""
    ea=vh_of(a)-L[a]/2; eb=vh_of(b)-L[b]/2
    return max(12.0, 8.0+max(0,ea)+max(0,eb))

def place(order,x):
    """given ordered list top->bottom, return center y dict or None. per-pair adaptive gap."""
    n=len(order)
    Ls=[L[ds] for ds in order]; vhs=[vh_of(ds) for ds in order]
    gs=[pair_gap(order[i-1],order[i]) for i in range(1,n)] if n>1 else []
    scale=1.0
    while True:
        eff=[g*scale for g in gs]
        center_span=sum(Ls)+sum(eff)-(Ls[0]+Ls[-1])/2
        avail=(TOP_LIM-BOT_LIM)-vhs[0]-vhs[-1]
        if center_span<=avail+1e-6:break
        scale-=0.02
        if scale<0.0:return None
    top_y=TOP_LIM-vhs[0]
    ys={};cy=top_y
    for i,ds in enumerate(order):
        if i>0:cy-=(Ls[i-1]+Ls[i])/2+eff[i-1]
        ys[ds]=cy
    for ds,y in ys.items():
        if y+vh_of(ds)>TOP_LIM+1e-6 or y-vh_of(ds)<BOT_LIM-1e-6:return None
    return ys,(sum(eff) if eff else 12.0)

# state: per column ordered list; locked columns fixed y
init_order={x:list(COLCH[x]) for x in COLS}
def get_centers(order,x):
    if x in LOCK:
        ys={ds:OY[ds] for ds in order}
        if x==3515: ys['U1024']=-497.0   # fix top overflow
        return ys,0.0
    return place(order,x)

def build_pads(centers):
    """return dict des-> arrays abs (Nx2), r(Nx), nets"""
    out={}
    for des,(a,nets) in PADS.items():
        cx=COLX[des];cy=centers[des]
        absxy=a[:,:2]+np.array([cx,cy])
        out[des]=(absxy,a[:,2],nets)
    return out

# fixed layer-1 pads (J, LED) for same-layer check with U
fix_pads=[]
for c in d['comps']:
    if c.get('layer')!=1 or c['des'].startswith('U'):continue
    for p in c['pins']:
        fix_pads.append((p['x'],p['y'],rpad(p),p.get('net') or '',c['des']))
fix_xy=np.array([[a[0],a[1]] for a in fix_pads]);fix_r=np.array([a[2] for a in fix_pads])
fix_net=[a[3] for a in fix_pads];fix_des=[a[4] for a in fix_pads]

CLEAR=6.5   # margin above 6
def min_gap(centers):
    """exact min same-layer different-net pad gap among all U pairs + U vs fixed. returns (min, violcount)."""
    P=build_pads(centers)
    ds=chips
    mind=1e9;nv=0
    fix_net_arr=np.array(fix_net)
    for i in range(len(ds)):
        a,ar,an=P[ds[i]]
        an_arr=np.array(an)
        for k in range(i+1,len(ds)):
            b,br,bn=P[ds[k]]
            dd=np.sqrt(((a[:,None,:]-b[None,:,:])**2).sum(2))
            g=dd-ar[:,None]-br[None,:]
            same=(an_arr[:,None]==np.array(bn)[None,:]) & (an_arr[:,None]!='')
            g=np.where(same,np.inf,g)
            gg=float(g.min())
            if gg<mind:mind=gg
            nv+=int((g<CLEAR).sum())
    # U vs fixed layer-1
    for des in ds:
        a,ar,an=P[des]
        an_arr=np.array(an)
        dd=np.sqrt(((a[:,None,:]-fix_xy[None,:,:])**2).sum(2))
        g=dd-ar[:,None]-fix_r[None,:]
        same=(an_arr[:,None]==fix_net_arr[None,:]) & (an_arr[:,None]!='')
        g=np.where(same,np.inf,g)
        gg=float(g.min())
        if gg<mind:mind=gg
        nv+=int((g<CLEAR).sum())
    return mind,nv

def wire_span(centers):
    P=build_pads(centers)
    total=0.0
    for nn,items in net_u.items():
        pts=[]
        for des,dx,dy,r in items:
            pts.append((COLX[des]+dx, centers[des]+dy))
        for fx,fy in fixed_net_pts.get(nn,[]):pts.append((fx,fy))
        if len(pts)<2:continue
        xs=[p[0] for p in pts];ys=[p[1] for p in pts]
        total+=(max(xs)-min(xs))+(max(ys)-min(ys))
    return total

def pin_dev(centers):
    s=0.0;cnt=0
    for des in chips:
        if ideal[des] is not None:
            s+=abs(centers[des]-ideal[des]);cnt+=1
    return s,cnt

def evaluate(order, want_check=True):
    centers={};sumg=0.0
    for x in COLS:
        r=get_centers(order[x],x)
        if r is None:return None
        ys,g=r
        centers.update(ys);sumg+=g
    if want_check:
        mind,nv=min_gap(centers)
        if nv:
            if globals().get('DEBUG'):
                bad=[]
                P=build_pads(centers)
                ds=chips
                for i in range(len(ds)):
                    for k in range(i+1,len(ds)):
                        a,ar,an=P[ds[i]];b,br,bn=P[ds[k]]
                        dd=np.sqrt(((a[:,None,:]-b[None,:,:])**2).sum(2));g=dd-ar[:,None]-br[None,:]
                        same=(np.array(an)[:,None]==np.array(bn)[None,:])&(np.array(an)[:,None]!='')
                        g=np.where(same,np.inf,g)
                        if g.min()<CLEAR:bad.append((float(g.min()),ds[i],ds[k]))
                bad.sort()
                print('BAD',bad[:12])
            return None
    else:
        mind=0
    pd,cnt=pin_dev(centers)
    ws=wire_span(centers)
    # left preference
    left=sum(nJ[des]*COLS.index(round(COLX[des])) for des in chips)
    gap_rew=sumg
    cost=pd*3.0 + ws*0.15 + left*40.0 - gap_rew*20.0
    return {'cost':cost,'centers':centers,'pd':pd,'ws':ws,'left':left,'gaps':sumg,'min':mind}

# init
DEBUG=True
state=copy.deepcopy(init_order)
ev=evaluate(state)
if ev is None:
    print('INIT INVALID');sys.exit(1)
print(f'init cost={ev["cost"]:.0f} pd={ev["pd"]:.0f} ws={ev["ws"]:.0f} left={ev["left"]:.0f} gap={ev["gaps"]:.0f} minpad={ev["min"]:.1f}')

random.seed(4242)
best=copy.deepcopy(state);bestev=ev
cur=copy.deepcopy(state);curev=ev
ITERS=int(sys.argv[1]) if len(sys.argv)>1 else 4000
T0=2000.0;Tend=1.0
acc=0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur)
    x=random.choice([xx for xx in COLS if xx not in LOCK])
    if len(new[x])>=2:
        a,b=random.sample(range(len(new[x])),2)
        new[x][a],new[x][b]=new[x][b],new[x][a]
    else:
        continue
    e=evaluate(new)
    if e is None:continue
    if e['cost']<curev['cost'] or random.random()<math.exp((curev['cost']-e['cost'])/T):
        cur,curev=new,e;acc+=1
        if e['cost']<bestev['cost']:
            best,bestev=new,e
    if (it+1)%500==0:
        print(f'it{it+1} best cost={bestev["cost"]:.0f} pd={bestev["pd"]:.0f} ws={bestev["ws"]:.0f} gap={bestev["gaps"]:.0f} acc={acc}')

print(f'\nFINAL cost={bestev["cost"]:.0f} pd={bestev["pd"]:.0f} ws={bestev["ws"]:.0f} left={bestev["left"]:.0f} gap={bestev["gaps"]:.0f} minpad={bestev["min"]:.1f}')
for x in COLS:
    r=get_centers(best[x],x)
    ys=r[0]
    print(f'x={x}: '+' '.join(f'{ds}@{ys[ds]:.1f}' for ds in best[x]))

out={}
for x in COLS:
    ys,g=get_centers(best[x],x)
    for ds in best[x]:
        out[ds]={'x':float(COLX[ds]),'y':round(ys[ds],2),'rot':comps[ds]['rot'],'layer':comps[ds]['layer']}
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
