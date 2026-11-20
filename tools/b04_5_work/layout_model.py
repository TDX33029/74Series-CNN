import json, math
D=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work/s05_dump2.json',encoding='utf-8'))
cs={c['des']:c for c in D['comps']}
BW,BH=3937.0079,3228.3465

def pads_at(des, rot, cx, cy, layer=None):
    """Pads in board frame for component rotation rot (0/90/180/270).
    Uses pad.rotation (absolute at dump time, comp rot was 0) + comp rot.
    Returns list of (x,y,kind,w,h) with kind C=circle R=rect, w,h = actual board extents."""
    c=cs[des]
    out=[]
    for p in c['pins']:
        if not p.get('pad'): continue
        dx=p['x']-c['x']; dy=p['y']-c['y']
        sh=p['pad']; kind=sh[0]; a=sh[1]; b=sh[2]
        # rotate position
        if rot==0: ndx,ndy=dx,dy
        elif rot==90: ndx,ndy=-dy,dx
        elif rot==180: ndx,ndy=-dx,-dy
        else: ndx,ndy=dy,-dx
        # rotate pad shape: base angle from pad.rotation (dump at comp rot 0)
        theta=(p.get('prot') or 0)+rot
        if round(theta)%180==0: w,h=a,b
        else: w,h=b,a
        if kind=='ELLIPSE' or abs(w-h)<0.01:
            out.append((cx+ndx,cy+ndy,'C',max(w,h),max(w,h)))
        else:
            out.append((cx+ndx,cy+ndy,'R',w,h))
    return out

def pad_gap(p1,p2):
    dx=abs(p2[0]-p1[0]); dy=abs(p2[1]-p1[1])
    k1,w1,h1=p1[2],p1[3],p1[4]; k2,w2,h2=p2[2],p2[3],p2[4]
    if k1=='C' and k2=='C':
        return math.hypot(dx,dy)-w1/2-w2/2
    if k1=='R' and k2=='R':
        ox=max(dx-(w1+w2)/2,0); oy=max(dy-(h1+h2)/2,0)
        return math.hypot(ox,oy)
    if k1=='C': k1,k2=k2,k1; w1,w2=w2,w1; h1,h2=h2,h1
    ox=max(dx-w1/2,0); oy=max(dy-h1/2,0)
    return math.hypot(ox,oy)-w2/2

def bbox(pads):
    return (min(p[0]-p[3]/2 for p in pads), max(p[0]+p[3]/2 for p in pads),
            min(p[1]-p[4]/2 for p in pads), max(p[1]+p[4]/2 for p in pads))

def yc(des,rot=90):
    return max(abs(p[1]) for p in pads_at(des,rot,0,0))
def xh(des,rot=90):
    return max(abs(p[0])+p[3]/2 for p in pads_at(des,rot,0,0))
def yh(des,rot=90):
    return max(abs(p[1])+p[4]/2 for p in pads_at(des,rot,0,0))

# header pads
HDR=[(p['x'],p['y'],'C',63,63) for p in cs['J20305']['pins'] if p.get('pad')]
