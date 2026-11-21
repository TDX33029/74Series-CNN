#!/usr/bin/env python3
"""B04-1_CONV1 offline re-layout optimizer.
Hard constraints replicate simulate.py checks 1-5 exactly.
Usage: python -I opt_relayout.py <board.json> <out.json> <w> <iters> <seed>
"""
import json, sys, re, math, random, copy, collections

def norm(n): return (n or '').upper()
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800.0,250.0)

def pad_half(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return (max(max(xs),-min(xs)), max(max(ys),-min(ys)))

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'))
    outf=sys.argv[2]
    W=float(sys.argv[3]) if len(sys.argv)>3 else 5.0
    ITERS=int(sys.argv[4]) if len(sys.argv)>4 else 120000
    SEED=int(sys.argv[5]) if len(sys.argv)>5 else 2026
    ALPHA=float(sys.argv[6]) if len(sys.argv)>6 else 1.0   # npin exponent in DEV term
    comps={c['des']:c for c in dump['comps']}
    chips=[c['des'] for c in dump['comps'] if c['des'].startswith('U')]

    # columns from current x clustering
    COLS=sorted(set(round(c['x']) for c in dump['comps'] if c['des'].startswith('U')))
    CI={x:i for i,x in enumerate(COLS)}

    # geometry
    L={};HW={};HHB={};HHP={}
    for d in chips:
        c=comps[d]
        bl,bw=body_dims(c['fp'])
        pw,ph=pad_half(c)                # already HALF extents
        L[d]=bl; HHB[d]=bl/2.0           # body half height (rot=90)
        HW[d]=pw                         # pad half width (== constraint half width)
        HHP[d]=ph                        # pad half height
    # body half width for check 3
    HBW={d:body_dims(comps[d]['fp'])[1]/2.0 for d in chips}

    # fixed rects for check 5 (J + LED only, per simulate.py)
    fixed=[]
    for c in dump['comps']:
        if c['des'].startswith(('J','LED')):
            pw,ph=pad_half(c)
            fixed.append((c['des'],c['x'],c['y'],pw,ph))

    # header ideal y + npin
    j=next(c for c in dump['comps'] if c['des'].startswith('J'))
    net_y=collections.defaultdict(list)
    for p in j['pins']:
        if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
    net_y={n:sum(v)/len(v) for n,v in net_y.items()}
    ideal={};npin={}
    for d in chips:
        ns=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
        ideal[d]=sum(net_y[n] for n in ns)/len(ns) if ns else None
        npin[d]=len(ns)

    # chip-chip strong connection weights
    uw=collections.Counter();net2u=collections.defaultdict(set)
    for d in chips:
        for p in comps[d]['pins']:
            if p['net'] and norm(p['net']) not in SKIP: net2u[p['net']].add(d)
    for n,us in net2u.items():
        us=sorted(us)
        for i in range(len(us)):
            for k in range(i+1,len(us)): uw[(us[i],us[k])]+=1
    OUT={'U7122','U7123','U14011'}

    # precompute net members for direct wire-span evaluation
    # each member: (des or None, base_x, base_y, dx, dy)
    net_members=[]
    net_pts=collections.defaultdict(list)
    for c in dump['comps']:
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP:
                net_pts[p['net']].append((c['des'],p['x'],p['y']))
    for n,pts in net_pts.items():
        if len(pts)<2: continue
        mem=[]
        for des,px,py in pts:
            c=comps[des]
            mem.append((des,px,py,px-c['x'],py-c['y']))
        net_members.append(mem)

    def wire_span(ys,xof):
        tot=0.0
        for mem in net_members:
            xmin=ymin=1e18;xmax=ymax=-1e18
            for des,px,py,dx,dy in mem:
                if des in xof:
                    xx=xof[des]+dx; yy=ys[des]+dy
                else:
                    xx=px; yy=py
                if xx<xmin:xmin=xx
                if xx>xmax:xmax=xx
                if yy<ymin:ymin=yy
                if yy>ymax:ymax=yy
            tot+=(xmax-xmin)+(ymax-ymin)
        return tot

    # original column top anchors
    COL_TOP={}
    for x in COLS:
        cl=[d for d in chips if round(comps[d]['x'])==x]
        if cl: COL_TOP[x]=max(comps[d]['y'] for d in cl)
    XTOP=3535

    def place(cols):
        ys={};gaps={}
        for x in COLS:
            cl=cols[x];n=len(cl)
            if n==0: gaps[x]=12;continue
            ytop_max=-11.8-HHP[cl[0]]
            ytop=min(COL_TOP.get(x,-200),ytop_max)
            g=12.0
            placed=None
            while g>=0.5:
                yy={};cy=ytop;yy[cl[0]]=cy
                for i in range(1,n):
                    cy-=HHB[cl[i-1]]+HHB[cl[i]]+g
                    yy[cl[i]]=cy
                bottom=cy-HHP[cl[-1]]
                top=yy[cl[0]]+HHP[cl[0]]
                if bottom>=-3216.2 and top<=-11.8:
                    placed=yy;gaps[x]=g;break
                g-=0.5
            if placed is None: return None,None
            ys.update(placed)
        return ys,gaps

    def feasible(ys,cols):
        xof={d:x for x in COLS for d in cols[x]}
        # R rects
        R={};B={};P={}
        for d in chips:
            x=xof[d];y=ys[d]
            R[d]=(x-HW[d],y-HHB[d],x+HW[d],y+HHB[d])
            B[d]=(x-HBW[d],y-HHB[d],x+HBW[d],y+HHB[d])
            P[d]=(x-HW[d],y-HHP[d],x+HW[d],y+HHP[d])
        # board check (check 4)
        for d in chips:
            a=P[d]
            if a[0]<11.8 or a[2]>3937-11.8 or a[1]<-3228+11.8 or a[3]>-11.8: return False
        # pairwise checks 1,2,3 (skip pairs dx>400, cannot overlap)
        for ii in range(len(chips)):
            a=chips[ii]
            for jj in range(ii+1,len(chips)):
                b=chips[jj]
                if abs(xof[a]-xof[b])>405: continue
                ra,rb=R[a],R[b]
                ox=min(ra[2],rb[2])-max(ra[0],rb[0]);oy=min(ra[3],rb[3])-max(ra[1],rb[1])
                if ox>0.01 and oy>0.01: return False       # check 1
                ba,bb=B[a],B[b]
                ox=min(ba[2],bb[2])-max(ba[0],bb[0]);oy=min(ba[3],bb[3])-max(ba[1],bb[1])
                if ox>0.01 and oy>0.01: return False       # check 3
                pa,pb=P[a],P[b]
                dx=max(pb[0]-pa[2],pa[0]-pb[2],0);dy=max(pb[1]-pa[3],pa[1]-pb[3],0)
                if (dx*dx+dy*dy)<36: return False          # check 2 gap<6
        # check 5 vs fixed
        for d in chips:
            pa=P[d]
            for fd,fx,fy,fw,fh in fixed:
                fa=(fx-fw,fy-fh,fx+fw,fy+fh)
                dx=max(fa[0]-pa[2],pa[0]-fa[2],0);dy=max(fa[1]-pa[3],pa[1]-fa[3],0)
                if (dx*dx+dy*dy)<36: return False
        return True

    def cost(ys,gaps,cols):
        xof={d:x for x in COLS for d in cols[x]}
        dev=sum(abs(ys[d]-ideal[d]) for d in chips if ideal[d] is not None)
        sp=wire_span(ys,xof)
        c=W*dev + ALPHA*sp
        for d in chips:
            c+=npin[d]*xof[d]*0.5
        for d in OUT: c+=(XTOP-xof[d])*200
        for x in COLS:
            if cols[x]: c+=max(0,12-gaps[x])*100*len(cols[x])
        return c

    # init: from a seed file if given ({"x": ["U..."]}), else current columns sorted by ideal y
    INIT={x:[] for x in COLS}
    if len(sys.argv)>7:
        seed_init=json.load(open(sys.argv[7],encoding='utf-8'))
        for x in COLS:
            INIT[x]=[d for d in seed_init.get(str(x),[]) if d in chips]
        used=set(d for x in COLS for d in INIT[x])
        for d in chips:
            if d not in used: INIT[round(comps[d]['x'])].append(d)
    else:
        for d in chips: INIT[round(comps[d]['x'])].append(d)
    def sortcol(cl):
        return sorted(cl,key=lambda d: (-(ideal[d] if ideal[d] is not None else -9999)))
    for x in COLS: INIT[x]=sortcol(INIT[x])
    # pin OUT chips to rightmost column (c9), preserve their set
    out_in_init=[d for d in OUT if any(d in INIT[x] for x in COLS)]
    # (we keep OUT soft via cost, but seed with them already at right where possible)

    random.seed(SEED)
    cur=copy.deepcopy(INIT)
    cys,cg=place(cur)
    if cys is None or not feasible(cys,cur):
        # try unsorted ordering
        cur=copy.deepcopy({x:[d for d in chips if round(comps[d]['x'])==x] for x in COLS})
        for x in COLS: cur[x]=sorted(cur[x],key=lambda d:-comps[d]['y'])
        cys,cg=place(cur)
        if cys is None or not feasible(cys,cur):
            print('INIT INFEASIBLE');return
    cc=cost(cys,cg,cur)
    bestc=cc;best=copy.deepcopy(cur);bestys=cys;bestg=cg
    T0=60000.0;Tend=5.0
    accept=0
    for it in range(ITERS):
        T=T0*(Tend/T0)**(it/ITERS)
        new=copy.deepcopy(cur)
        op=random.random()
        if op<0.25:
            x=random.choice(COLS)
            if len(new[x])>=2:
                a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
        elif op<0.50:
            xs=random.sample(COLS,2)
            if new[xs[0]]:
                d=new[xs[0]].pop(random.randrange(len(new[xs[0]])));new[xs[1]].append(d)
        elif op<0.68:
            xi=random.randrange(len(COLS)-1);x1,x2=COLS[xi],COLS[xi+1]
            if new[x1] and new[x2]:
                a=random.randrange(len(new[x1]));b=random.randrange(len(new[x2]))
                new[x1][a],new[x2][b]=new[x2][b],new[x1][a]
        elif op<0.86:
            # targeted swap: chip with large deviation <-> chip whose y matches its ideal
            if ideal[chips[random.randrange(len(chips))]] is None: continue
            d=max(chips,key=lambda q:(abs(cys[q]-ideal[q])*npin[q] if ideal[q] is not None else -1) if q in cys else -1)
            if ideal[d] is None: continue
            xd=next((xx for xx in COLS if d in new[xx]),None)
            if xd is None: continue
            # find chip e in any other column whose y is closest to ideal[d]
            cand=[(abs(cys[e]-ideal[d]),e,xx) for xx in COLS if xx!=xd for e in new[xx] if e in cys]
            if not cand: continue
            cand.sort()
            _,e,xe=cand[random.randrange(min(3,len(cand)))]
            ia=new[xd].index(d);ib=new[xe].index(e)
            new[xd][ia],new[xe][ib]=new[xe][ib],new[xd][ia]
        elif op<0.94:
            # sort a column by ideal y (descending -> top to bottom)
            x=random.choice(COLS)
            new[x]=sorted(new[x],key=lambda d:(-(ideal[d] if ideal[d] is not None else -9999)))
        else:
            x=random.choice(COLS)
            new[x]=list(reversed(new[x]))
        ys,g=place(new)
        if ys is None: continue
        if not feasible(ys,new): continue
        nc=cost(ys,g,new)
        if nc<cc or random.random()<math.exp(min(0,(cc-nc)/T)):
            cur,cc=new,nc;cys=ys;accept+=1
            if nc<bestc: bestc=nc;best=copy.deepcopy(new);bestys=ys;bestg=g

    # finalize
    out={}
    for d in chips:
        x=next((xx for xx in COLS if d in best[xx]),COLS[0])
        out[d]={'x':x,'y':round(bestys[d],1),'rot':comps[d]['rot'],'layer':comps[d]['layer']}
    # header deviation + wire span for this solution
    dev=sum(abs(bestys[d]-ideal[d]) for d in chips if ideal[d] is not None)
    # wire span
    sh={d:(out[d]['x']-comps[d]['x'],out[d]['y']-comps[d]['y']) for d in chips}
    net_pts=collections.defaultdict(list)
    for c in dump['comps']:
        sx,sy=sh.get(c['des'],(0,0))
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP:
                net_pts[p['net']].append((p['x']+sx,p['y']+sy))
    span=0
    for n,pts in net_pts.items():
        if len(pts)<2:continue
        xs=[p[0] for p in pts];ys2=[p[1] for p in pts]
        span+=(max(xs)-min(xs))+(max(ys2)-min(ys2))
    if __debug__ and sys.argv[0].find('dbg')>=0:
        reys,reg=place(best)
        print('DEBUG place(best) vs bestys:')
        for dd in ['U7114','U7115','U14009','U14007']:
            print(f'  VAL {dd}: bestys={bestys[dd]:.1f} HHP={HHP[dd]:.1f} HHB={HHB[dd]:.1f} top={bestys[dd]+HHP[dd]:.1f}')
        for d in chips:
            if abs(reys[d]-bestys[d])>0.05:
                print(f'  MISMATCH {d}: place={reys[d]:.1f} bestys={bestys[d]:.1f} HHP={HHP[d]:.1f}')
        for d in chips:
            a=P[d] if False else None
            top=bestys[d]+HHP[d];bot=bestys[d]-HHP[d]
            if top>-11.8 or bot<-3228+11.8:
                print(f'  BOARD-BAD {d}: y={bestys[d]:.1f} top={top:.1f} bot={bot:.1f}')
    print(f'w={W} seed={SEED} feat={feasible(bestys,best)} cost={bestc:.0f} accept={accept} DEV={dev:.0f} SPAN={span:.0f}')
    for x in COLS:
        print(f'  x={x} gap={bestg[x]:.1f}: '+' '.join(f'{d}@{bestys[d]:.0f}' for d in sorted(best[x],key=lambda d:-bestys[d])))
    json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)

if __name__=='__main__':main()
