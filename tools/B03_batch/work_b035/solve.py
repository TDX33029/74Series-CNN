#!/usr/bin/env python3
"""B03-5_MEMORY 离线布局求解：模拟退火。
硬约束: 同层焊盘真实间隙>=6mil、本体不重叠、板框内、同列相邻本体间隙>=Gmin、异层带避让。
目标: 排针y偏差(主) + 走线跨度(次) + 强连接相邻 + 间隙奖励。
只读 board.json，输出候选 layout 到 stdout(由外部写文件)。
"""
import json, re, math, random, collections, copy

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\data\B03-5_MEMORY_board.json'
dump = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in dump['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()

# outline
for o in dump['outline']:
    p = o['polygon']
    if p[0]=='R':
        X0,Ytop,W,H = float(p[1]),float(p[2]),float(p[3]),float(p[4])
X1, Y0 = X0+W, Ytop-H
EDGE=11.8

def fp_LW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)

# per-chip geometry (pins relative to center)
def geom(c):
    L,W=fp_LW(c['fp'])
    px=[];py=[]
    pr=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pr.append(r)
        px.append((p['x']-r-c['x'], p['x']+r-c['x']))
        py.append((p['y']-r-c['y'], p['y']+r-c['y']))
    # pad extents
    pbelow = max(-b for a,b in py)   # max extent downward (y neg)
    pabove = max(a for a,b in py)
    pl = max(-a for a,b in px); prt = max(b for a,b in px)
    # pin offsets (for wire span)
    offs=[(p['x']-c['x'],p['y']-c['y'],r,p['net']) for p,r in zip(c['pins'],pr)]
    return dict(L=L,W=W,pbelow=pbelow,pabove=pabove,pl=pl,pr=prt,offs=offs)

chips=[d for d in comps if d.startswith('U')]
G={d:geom(comps[d]) for d in chips}

# J ideal y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};npin={}
for d in chips:
    ns=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    ideal[d]=sum(net_y[n] for n in ns)/len(ns) if ns else -1500
    npin[d]=len(ns)

# U-U strong connections
uw=collections.Counter(); net2u=collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP: net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)): uw[(us[a],us[b])]+=1

# candidate columns (x), 400mil spacing within safe area; exclude back-SMD band x>=3300
XS=[540,940,1340,1740,2140,2540]

def min_body_gap(d1,d2):
    # 同列: d1 在上(y大), d2 在下(y小), 需焊盘真实间隙>=6
    return 6.0+G[d1]['pbelow']+G[d2]['pabove']-G[d1]['L']/2-G[d2]['L']/2

def place(col):
    """col: list of des top->bottom(按理想y降序)。返回 {des:y} 或 None"""
    if not col: return {}
    ys={}
    for i,d in enumerate(col):
        if i==0:
            y=ideal[d]
            y=min(y, -EDGE-G[d]['pabove'])
        else:
            prev=col[i-1]
            gap=max(24.0, min_body_gap(prev,d)+1.0)
            y=ys[prev]-(G[prev]['L']/2+G[d]['L']/2+gap)
        ys[d]=y
    # bottom overflow -> shift whole column up
    mb=min(ys[d]-G[d]['pbelow'] for d in col)
    if mb < Y0+EDGE:
        dy=(Y0+EDGE)-mb
        for d in col: ys[d]+=dy
    # top overflow check
    for d in col:
        if ys[d]+G[d]['pabove'] > Ytop-EDGE: return None
    return ys

def pad_ok(assign, ys):
    """相邻列焊盘真实间隙检查(同层不同网络). 用实际pad中心+半径."""
    pads=[]
    for x,col in assign.items():
        for d in col:
            y=ys[d]
            for dx,dy,r,net in G[d]['offs']:
                pads.append((x+dx,y+dy,r,net or '',d))
    for i in range(len(pads)):
        x1,y1,r1,n1,d1=pads[i]
        for k in range(i+1,len(pads)):
            x2,y2,r2,n2,d2=pads[k]
            if d1==d2: continue
            if n1 and n2 and n1==n2: continue
            if math.hypot(x1-x2,y1-y2) < r1+r2+6.0-1e-6:
                return False,(d1,d2)
    return True,None

def wire_span(assign,ys):
    net_pts=collections.defaultdict(list)
    # U pins translated
    for x,col in assign.items():
        for d in col:
            for dx,dy,r,net in G[d]['offs']:
                if net and norm(net) not in SKIP:
                    net_pts[net].append((x+dx,ys[d]+dy))
    # J pins fixed
    for p in j['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net_pts[p['net']].append((p['x'],p['y']))
    # fixed LED/Q/R/RP pins
    for c in dump['comps']:
        if c['des'].startswith('U') or c['des'].startswith('J'):continue
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP:
                net_pts[p['net']].append((p['x'],p['y']))
    tot=0
    for n,pts in net_pts.items():
        if len(pts)<2:continue
        xs=[q[0] for q in pts];yq=[q[1] for q in pts]
        tot+=(max(xs)-min(xs))+(max(yq)-min(yq))
    return tot

def xof(assign):
    return {d:x for x,col in assign.items() for d in col}

def cost(assign,ys):
    xo=xof(assign)
    pd=sum(abs(ys[d]-ideal[d])*npin[d] for d in chips)
    ws=wire_span(assign,ys)
    adj=0
    for (a,b),n in uw.items():
        if n>=2: adj+=(abs(xo[a]-xo[b]))*n*0.5
    left=sum(npin[d]*xo[d] for d in chips)*0.3
    # gap reward: prefer body gaps >=24 (physically required for DIP pad clearance)
    gaps=[]
    for x,col in assign.items():
        for i in range(1,len(col)):
            gaps.append(ys[col[i-1]]-ys[col[i]]-G[col[i-1]]['L']/2-G[col[i]]['L']/2)
    gr=sum(max(0,24-g)*5 for g in gaps)
    return pd*15.0 + ws*0.01 + adj + left + gr, pd, ws, adj, gr

def eval_assign(assign):
    ys={}
    for x,col in assign.items():
        yy=place(col)
        if yy is None: return None
        ys.update(yy)
    ok,detail=pad_ok(assign,ys)
    if not ok: return None
    c,pd,ws,adj,gr=cost(assign,ys)
    return c,ys,pd,ws,adj,gr

# init assignment: baseline columns (nearest XS)
init={x:[] for x in XS}
for d in chips:
    bx=comps[d]['x']
    x=min(XS,key=lambda xx:abs(xx-bx))
    init[x].append(d)
for x in XS:
    init[x].sort(key=lambda d:-ideal[d])

random.seed(20261021)
cur=copy.deepcopy(init)
ev=eval_assign(cur)
if ev is None:
    print('INIT invalid');raise SystemExit(1)
bestc,bestys,bpd,bws,badj,bgr=ev
best=copy.deepcopy(cur)
c=ev[0]
ITERS=60000
for it in range(ITERS):
    T=2000.0*(0.01/2000.0)**(it/ITERS)
    new=copy.deepcopy(cur)
    op=random.random()
    if op<0.45:  # swap two chips between columns
        xa,xb=random.sample(XS,2)
        if new[xa] and new[xb]:
            a=random.randrange(len(new[xa]));b=random.randrange(len(new[xb]))
            new[xa][a],new[xb][b]=new[xb][b],new[xa][a]
    elif op<0.8:  # move one chip to another column
        xa,xb=random.sample(XS,2)
        if new[xa]:
            d=new[xa].pop(random.randrange(len(new[xa])))
            new[xb].append(d)
    else:  # swap order within a column
        x=random.choice(XS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
    for x in XS: new[x].sort(key=lambda d:-ideal[d])
    ev2=eval_assign(new)
    if ev2 is None: continue
    c2=ev2[0]
    if c2<c or random.random()<math.exp((c-c2)/T):
        cur,c=new,c2
        if c2<bestc:
            bestc,bestys,bpd,bws,badj,bgr=ev2
            best=copy.deepcopy(new)

print('=== 最优解 ===')
print('cost=%.0f pin_dev=%.0f wire_span=%.0f adj=%.0f gaprew=%.0f'%(bestc,bpd,bws,badj,bgr))
out={}
for x in XS:
    if not best[x]: continue
    print('列 x=%d :'%x)
    for i,d in enumerate(best[x]):
        gap=''
        if i>0:
            pv=best[x][i-1]
            g=bestys[pv]-bestys[d]-G[pv]['L']/2-G[d]['L']/2
            gap=' body_gap=%.1fmil'%g
        print('   %s y=%.0f ideal=%.0f dev=%.0f%s'%(d,bestys[d],ideal[d],abs(bestys[d]-ideal[d]),gap))
        out[d]={'x':x,'y':round(bestys[d],1),'rot':int(comps[d]['rot']),'layer':comps[d]['layer']}
json.dump(out,open(r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\work_b035\candidate.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出 candidate.json')
