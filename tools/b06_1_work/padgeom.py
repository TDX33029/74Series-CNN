"""Pad geometry for B06-1: parse s03_pads, transform rot=90, exact-ish clearance."""
import json, math

P = r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\s03_pads.json'
COMPS = json.load(open(P, encoding='utf-8'))['comps']
BY = {c['d']: c for c in COMPS}
BOARD = (0.0, -3228.3465, 3937.0079, 0.0)  # xmin,ymin,xmax,ymax

def _cap_pts(pad):
    """Return list of (x,y) polygon points approximating pad at origin."""
    t = pad[0]
    w, h = pad[1], pad[2]
    if t == 'RECT':
        return [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
    if t in ('ELLIPSE',):
        pts=[]
        n=24
        for i in range(n):
            a=2*math.pi*i/n
            pts.append((w/2*math.cos(a), h/2*math.sin(a)))
        return pts
    if t in ('OVAL',):
        # stadium: long axis = w if w>=h else h
        pts=[]; n=16
        if w >= h:
            r=h/2.0; L=(w-h)/2.0
            for i in range(n+1):
                a=-math.pi/2+math.pi*i/n
                pts.append((L+r*math.cos(a), r*math.sin(a)))
            for i in range(n+1):
                a=math.pi/2+math.pi*i/n
                pts.append((-L+r*math.cos(a), r*math.sin(a)))
        else:
            r=w/2.0; L=(h-w)/2.0
            for i in range(n+1):
                a=0+math.pi*i/n
                pts.append((r*math.cos(a), L+r*math.sin(a)))
            for i in range(n+1):
                a=math.pi+math.pi*i/n
                pts.append((r*math.cos(a), -L+r*math.sin(a)))
        return pts
    return [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]

def local_pads(des):
    """pads as (padnumber, dx, dy, pad) for rot=0 relative to comp origin."""
    c=BY[des]
    out=[]
    for p in c['pins']:
        out.append((p['n'], p['x']-c['x'], p['y']-c['y'], p['pad']))
    return out

def rot_pads(des, rot):
    """global pad polys for given rot, comp at (0,0). rot in {0,90,180,270}."""
    res=[]
    for n,dx,dy,pad in local_pads(des):
        r=rot%360
        if r==0: x,y=dx,dy
        elif r==90: x,y=-dy,dx
        elif r==180: x,y=-dx,-dy
        else: x,y=dy,-dx
        poly=[(x+px,y+py) for px,py in _cap_pts(pad)]
        res.append((n,x,y,poly,pad))
    return res

def comp_extent(des, rot):
    """pin-row half extents L(y) and W(x) from actual pads at rot, plus pad y half max."""
    pads=rot_pads(des,rot)
    xs=[p[1] for p in pads]; ys=[p[2] for p in pads]
    W=max(abs(min(xs)),abs(max(xs))); L=max(abs(min(ys)),abs(max(ys)))
    return W,L

def seg_dist(a,b,c,d):
    def pt_seg(p,s,e):
        vx,vy=e[0]-s[0],e[1]-s[1]; wx,wy=p[0]-s[0],p[1]-s[1]
        l2=vx*vx+vy*vy
        t=0.0 if l2==0 else max(0.0,min(1.0,(wx*vx+wy*vy)/l2))
        return math.hypot(p[0]-(s[0]+t*vx), p[1]-(s[1]+t*vy))
    def inter(p1,p2,p3,p4):
        def ccw(A,B,C): return (C[1]-A[1])*(B[0]-A[0]) > (B[1]-A[1])*(C[0]-A[0])
        return ccw(p1,p3,p4)!=ccw(p2,p3,p4) and ccw(p1,p2,p3)!=ccw(p1,p2,p4)
    if inter(a,b,c,d): return 0.0
    return min(pt_seg(a,c,d),pt_seg(b,c,d),pt_seg(c,a,b),pt_seg(d,a,b))

def poly_dist(p1,p2):
    best=1e9
    n1=len(p1); n2=len(p2)
    for i in range(n1):
        a=p1[i]; b=p1[(i+1)%n1]
        for j in range(n2):
            d=seg_dist(a,b,p2[j],p2[(j+1)%n2])
            if d<best: best=d
    return best

def pad_gap(pa,pb):
    return poly_dist(pa[3],pb[3])

if __name__=='__main__':
    for d in ['U8066','U8068','U8082','U8144','U8187','U8090']:
        W,L=comp_extent(d,90)
        print(d, 'W=%.2f L=%.2f'%(W,L), 'pads',len(local_pads(d)))
