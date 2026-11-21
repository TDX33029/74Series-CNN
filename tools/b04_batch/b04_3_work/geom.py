#!/usr/bin/env python3
"""Shared geometry + metrics for B04-3_CONV1 offline relayout.
Replicates simulate.py geometry EXACTLY (pad spans measured in the dump,
then re-centred on the candidate x/y) so an optimizer can search safely.
"""
import json, re, math, collections

BOARD = json.load(open('tools/b04_batch/data/B04-3_CONV1_board.json', encoding='utf-8'))
COMPS = {c['des']: c for c in BOARD['comps']}
CHIPS = sorted(c['des'] for c in BOARD['comps'] if c['des'].startswith('U'))
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}

def norm(n): return (n or '').upper()

def body_dims(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp)
    if m: return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4
    return None, None

def pad_extent(c):
    xs=[]; ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r, p['x']+r]; ys += [p['y']-r, p['y']+r]
    return (max(xs)-min(xs), max(ys)-min(ys)) if xs else (0,0)

# precompute per-chip spans (from dump orientation)
SPAN={}
for d in CHIPS:
    c=COMPS[d]
    pw,ph=pad_extent(c)
    bl,bw=body_dims(c['fp'])
    b=c['bbox']; sw=b['maxX']-b['minX']; sh=b['maxY']-b['minY']
    SPAN[d]=(pw,ph,bl,bw,sw,sh)

def rects(d, x, y, rot):
    """Return (Rconstraint, Bbody, Ppad, Ssilk) as (x0,y0,x1,y1)."""
    pw,ph,bl,bw,sw,sh=SPAN[d]
    if rot==90:
        cw,ch=pw,max(ph,bl or 0); bwa,bha=bw,bl; pwa,pha=pw,ph; swa,sha=sw,sh
    else:
        cw,ch=max(ph,bl or 0),pw; bwa,bha=bl,bw; pwa,pha=ph,pw; swa,sha=sh,sw
    def mk(w,h): return (x-w/2,y-h/2,x+w/2,y+h/2)
    return mk(cw,ch),mk(bwa,bha),mk(pwa,pha),mk(swa,sha)

def ov(a,b):
    x=min(a[2],b[2])-max(a[0],b[0]); y=min(a[3],b[3])-max(a[1],b[1])
    return x*y if (x>0 and y>0) else 0.0

def gap(a,b):
    dx=max(b[0]-a[2],a[0]-b[2],0); dy=max(b[1]-a[3],a[1]-b[3],0)
    return (dx*dx+dy*dy)**0.5

# fixed J/LED rects
FIXED_RECT={}
for c in BOARD['comps']:
    if c['des'].startswith(('J','LED')):
        pw,ph=pad_extent(c)
        FIXED_RECT[c['des']]=(c['x']-pw/2,c['y']-ph/2,c['x']+pw/2,c['y']+ph/2)

def violations(layout, detail=False):
    """Return dict with simulate.py 5-check counts + score (lower=better, 0=PASS)."""
    R={};B={};P={};S={}
    for d,v in layout.items():
        R[d],B[d],P[d],S[d]=rects(d,v['x'],v['y'],v['rot'])
    ds=sorted(layout)
    c1=c2=c3=c4=c5=0
    det=[]
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a,b=ds[i],ds[j]
            o=ov(R[a],R[b])
            if o>0.01:
                c1+=1
                if detail: det.append(('C1',a,b,round(o)))
            g=gap(P[a],P[b])
            if g<6:
                c2+=1
                if detail: det.append(('C2',a,b,round(g,1)))
            o=ov(B[a],B[b])
            if o>0.01:
                c3+=1
                if detail: det.append(('C3',a,b,round(o)))
    for d in ds:
        a=P[d]
        if a[0]<11.8 or a[2]>3937-11.8 or a[1]<-3228+11.8 or a[3]>-11.8:
            c4+=1
            if detail: det.append(('C4',d,None,tuple(round(x) for x in a)))
    for d in ds:
        a=P[d]
        for fd,fa in FIXED_RECT.items():
            if gap(a,fa)<6:
                c5+=1
                if detail: det.append(('C5',d,fd,round(gap(a,fa),1)))
    # continuous penalty for smoother SA (overlap area / gap deficit / outline deficit)
    pen=0.0
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a,b=ds[i],ds[j]
            pen+=ov(R[a],R[b])*2.0
            g=gap(P[a],P[b])
            if g<8: pen+=(8-g)**2*4
            pen+=ov(B[a],B[b])*3.0
    for d in ds:
        a=P[d]
        pen+=max(0,11.8-a[0])**2*10+max(0,a[2]-(3937-11.8))**2*10
        pen+=max(0,a[1]+3228-11.8)**2*10+max(0,a[3]+11.8)**2*10
    for d in ds:
        a=P[d]
        for fd,fa in FIXED_RECT.items():
            g=gap(a,fa)
            if g<8: pen+=(8-g)**2*4
    res={'c1':c1,'c2':c2,'c3':c3,'c4':c4,'c5':c5,'pen':pen}
    if detail: res['detail']=det
    return res

# ---- net analysis (from PCB pads) ----
JNET_Y=collections.defaultdict(list)
for p in COMPS['J20303']['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        JNET_Y[p['net']].append(p['y'])
JNET_Y={n:sum(v)/len(v) for n,v in JNET_Y.items()}

IDEAL={};NPIN={}
for d in CHIPS:
    ns={p['net'] for p in COMPS[d]['pins'] if p['net'] in JNET_Y}
    IDEAL[d]=sum(JNET_Y[n] for n in ns)/len(ns) if ns else None
    NPIN[d]=len(ns)

UW=collections.Counter(); NET2U=collections.defaultdict(set)
for d in CHIPS:
    for p in COMPS[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            NET2U[p['net']].add(d)
for n,us in NET2U.items():
    us=sorted(us)
    for i in range(len(us)):
        for j in range(i+1,len(us)):
            UW[(us[i],us[j])]+=1
STRONG=[(a,b,n) for (a,b),n in UW.items() if n>=4]

def baseline_metrics():
    lay={d:{'x':COMPS[d]['x'],'y':COMPS[d]['y'],'rot':COMPS[d]['rot']} for d in CHIPS}
    dev=sum(abs(lay[d]['y']-IDEAL[d]) for d in CHIPS if IDEAL[d] is not None)
    strong=sum((abs(lay[a]['x']-lay[b]['x'])+abs(lay[a]['y']-lay[b]['y']))*n for a,b,n in STRONG)
    return dev,strong

if __name__=='__main__':
    lay={d:{'x':COMPS[d]['x'],'y':COMPS[d]['y'],'rot':COMPS[d]['rot']} for d in CHIPS}
    print('baseline violations:',violations(lay,detail=True))
    print('baseline dev/strong:',baseline_metrics())
    print('IDEAL/NPIN:')
    for d in CHIPS:
        print(f'  {d} ideal={IDEAL[d] and round(IDEAL[d],1)} npin={NPIN[d]} x={COMPS[d]["x"]:.1f} y={COMPS[d]["y"]:.1f}')
